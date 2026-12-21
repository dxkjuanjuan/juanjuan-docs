"""从原始记录复算统计量。输入与口径见 references/data.md。"""
import argparse
import csv
import json
import math
import statistics
from pathlib import Path
from zipfile import BadZipFile
from json_input import read_json


def read_rows(path):
    suffix = path.suffix.lower()
    if suffix == ".json":
        rows = read_json(path)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError("JSON 需要对象数组")
        return rows
    if suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            table = list(csv.reader(stream, strict=True))
    elif suffix == ".xlsx":
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, data_only=False, keep_links=False)
        table = []
        try:
            sheet = book.worksheets[0]
            # Producer-supplied dimensions can omit physical rows and formulas.
            sheet.reset_dimensions()
            for row in sheet:
                for cell in row:
                    if cell.data_type in ("f", "e"):
                        raise ValueError(f"{cell.coordinate} 公式或错误值待复核，请独立复算")
                table.append([cell.value for cell in row])
        finally:
            book.close()
    else:
        raise ValueError("仅支持 CSV、JSON、XLSX")
    if not table:
        raise ValueError("输入为空")
    header = table[0]
    if (any(not isinstance(k, str) or not k.strip() for k in header)
            or not header or len(set(header)) != len(header)):
        raise ValueError("表头为空或重复")
    return [dict(zip(header, values, strict=True)) for values in table[1:]]


def number(value, name):
    try:
        result = float(value)
    except (TypeError, ValueError):
        result = math.nan
    if isinstance(value, bool) or not math.isfinite(result):
        raise ValueError(f"{name} 缺值或非有限数值，收到 {value!r}")
    return result


def flag(row, key, index):
    value = str(row.get(key)).strip().lower()
    if value not in ("0", "1", "false", "true"):
        raise ValueError(f"第 {index} 条 {key} 应为 0/1 或 true/false")
    return value in ("1", "true")


def summarize(values, args):
    n = len(values)
    mean = statistics.mean(values) if n else None
    std = statistics.stdev(values) if n > 1 else None
    u_a = std / math.sqrt(n) if n > 1 else None
    result = dict(n=n, mean=mean, std=std, u_a=u_a,
                  min=min(values, default=None), max=max(values, default=None))
    if args.threshold is not None:
        limit = number(args.threshold, "达标下限")
        result.update(threshold=limit, passed=mean >= limit if n else None)
    if args.reference is not None:
        ref = number(args.reference, "参考值")
        if ref == 0:
            raise ValueError("参考值为零，无法计算相对误差")
        result.update(reference=ref, relative_error=abs((mean-ref)/ref) if n else None)
    if args.type_b is not None or args.component:
        u_b = number(args.type_b or 0, "B 类标准不确定度")
        terms = [(number(c, "灵敏系数"), number(u, "标准不确定度"))
                 for c, u in args.component]
        if u_b < 0 or any(u < 0 for _, u in terms):
            raise ValueError("标准不确定度必须非负")
        if u_a is None:
            raise ValueError("合成 A 类分量至少需要两个样本")
        result.update(u_b=u_b, components=terms,
                      u_combined=math.hypot(u_a, u_b, *(c*u for c, u in terms)))
    return result


def fit_curve(x, y, degree):
    import numpy as np
    if len(set(x)) <= degree:
        raise ValueError("拟合欠定，需要至少 阶数 + 1 个不同的 x")
    try:
        with np.errstate(all="raise"):
            coef, _, rank, *_ = np.polyfit(x, y, degree, full=True)
            if rank < degree + 1:
                raise ValueError("拟合矩阵秩不足")
            errors = y - np.polyval(coef, x)
            total = np.sum((np.array(y) - statistics.mean(y)) ** 2)
            r2 = float(1 - np.sum(errors**2) / total) if total else None
    except np.linalg.LinAlgError as exc:
        raise ValueError("拟合未收敛") from exc
    return dict(coefficients=coef.tolist(), residuals=errors.tolist(), r_squared=r2)


def draw_chart(args, x, y, result):
    from matplotlib.figure import Figure
    from matplotlib import rc_context
    import numpy as np
    if not x or args.chart.suffix.lower() != ".png":
        raise ValueError("绘图需要有效样本和 PNG 输出路径")
    with rc_context({"font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"]}):
        fig = Figure(figsize=(8, 4), layout="constrained")
        ax = fig.subplots()
        ax.scatter(x, y, label="Observations", zorder=3)
        if args.fit:
            grid = np.linspace(min(x), max(x), 400)
            curve = np.polyval(result["fit"]["coefficients"], grid)
            ax.plot(grid, curve, "--", label="Least squares")
        for i, (start, stop) in enumerate(result["gaps"]):
            ax.axvspan(start, stop, color="lightgrey", alpha=.6, label=None if i else "Missing")
        ax.set(xlabel=f"{args.x} ({args.x_unit})", ylabel=f"{args.y} ({result['unit']})")
        ax.legend()
        with args.chart.open("xb") as stream:
            fig.savefig(stream, format="png", dpi=160)


def analyse(args):
    rows = read_rows(args.input)
    if not rows:
        raise ValueError("数据为空")
    if (args.fit or args.chart or args.step is not None) and not args.x:
        raise ValueError("拟合、绘图和缺测检查需要 --x")
    unit = args.unit or rows[0].get("unit")
    ids, excluded, x, y = set(), [], [], []
    for index, row in enumerate(rows, 1):
        if row.get("unit", unit) != unit:
            raise ValueError(f"第 {index} 条单位不一致，请先核对换算")
        if args.id:
            identity = row.get(args.id)
            if identity is None or not str(identity).strip():
                raise ValueError(f"第 {index} 条缺少 {args.id}")
            ids.add(identity)
        if args.trials:
            timely = flag(row, "on_time", index)
            if not timely or not flag(row, "correct", index):
                excluded.append(dict(index=index, reason="wrong" if timely else "timeout"))
                continue
        y.append(number(row.get(args.y), f"第 {index} 条 {args.y}"))
        if args.x:
            x.append(number(row.get(args.x), f"第 {index} 条 {args.x}"))
    result = dict(rows=rows, total=len(rows), y=args.y, unit=unit,
                  independent_units=len(ids) if args.id else None, **summarize(y, args))
    if args.trials:
        result.update(successes=len(y), success_rate=len(y)/len(rows), excluded=excluded)
    if args.x:
        result.update(x=args.x, x_unit=args.x_unit, gaps=[])
    if args.step is not None:
        step = number(args.step, "采样周期")
        if step <= 0 or any(a >= b for a, b in zip(x, x[1:])):
            raise ValueError("采样周期必须为正，x 必须严格递增")
        result["gaps"] = [[a + step, b] for a, b in zip(x, x[1:])
                          if b-a > step and not math.isclose(b-a, step)]
    if args.fit:
        result["fit"] = fit_curve(x, y, args.fit)
    if args.chart:
        draw_chart(args, x, y, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--y", required=True, help="测量列")
    parser.add_argument("--unit", help="测量单位")
    parser.add_argument("--id", help="独立实验单位标识列")
    parser.add_argument("--trials", action="store_true", help="仅统计按时且正确的记录")
    parser.add_argument("--threshold", type=float, help="均值达标下限")
    parser.add_argument("--reference", type=float, help="非零参考值")
    parser.add_argument("--type-b", type=float, help="B 类标准不确定度")
    parser.add_argument("--component", action="append", nargs=2, type=float, default=[],
                        metavar=("C", "U"), help="附加独立分量的灵敏系数和标准不确定度")
    parser.add_argument("--x", help="横轴列")
    parser.add_argument("--x-unit", help="横轴单位")
    parser.add_argument("--fit", type=int, choices=(1, 2, 3), help="多项式拟合阶数")
    parser.add_argument("--step", type=float, help="预期采样间隔")
    parser.add_argument("--chart", type=Path, help="新建 PNG 散点图")
    args = parser.parse_args()
    try:
        print(json.dumps(analyse(args), allow_nan=False, default=str, indent=2))
    except ImportError as exc:
        parser.error(f"缺少依赖 {exc.name}，该项待验")
    except (ValueError, TypeError, OSError, ArithmeticError, BadZipFile, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
