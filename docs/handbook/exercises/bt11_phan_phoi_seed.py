"""Bài 14.1: So sánh hai cấu hình khi kết quả dao động theo seed (kiểm định theo cặp).

Dữ liệu: reports/research/distribution_full.json (10 mô hình, mỗi mô hình train với một nhóm seed riêng, mọi cấu hình
danh mục chạy trên cùng 10 mô hình đó). Chạy: .venv\Scripts\python.exe docs\handbook\exercises\bt11_phan_phoi_seed.py
"""
import _setup  # noqa: F401
import json
from itertools import product
from math import comb

import pandas as pd

A, B = "k5 R5 VN30", "k5 R10 VN30"       # A có hơn B không?

report = json.load(open("reports/research/distribution_full.json", encoding="utf-8"))
res = pd.DataFrame(report["rows"]).pivot(index="group", columns="config", values="total_return")

print("Tổng lợi nhuận mỗi nhóm seed (cùng cấu hình, chỉ khác mô hình được train):")
print((res[[A, B]] * 100).round(0).astype(int).T.to_string())
for c in (A, B):
    print(f"  {c}: nhỏ nhất {res[c].min():+.0%}, trung vị {res[c].median():+.0%}, lớn nhất {res[c].max():+.0%}")

# (1) So rời: lấy một kết quả của A và một kết quả của B từ HAI mô hình khác nhau
pairs = [(res.loc[i, A], res.loc[j, B]) for i, j in product(res.index, res.index) if i != j]
unpaired = sum(a > b for a, b in pairs) / len(pairs)
print(f"\nSo rời (A của mô hình i với B của mô hình j ≠ i): A hơn B ở {unpaired:.0%} số cặp")

# (2) So theo cặp: cùng một mô hình, A hơn B bao nhiêu lần?
diff = (res[A] - res[B]).dropna()
wins, n = int((diff > 0).sum()), len(diff)
k = min(wins, n - wins)
p = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2**n)       # kiểm định dấu hai phía
print(f"So theo cặp (cùng mô hình): A hơn B ở {wins}/{n} mô hình, chênh trung vị {diff.median():+.0%}, p = {p:.3f}")

saved = report["paired_vs_reference"][A]
assert (saved["a_wins"], saved["groups"]) == (wins, n) and abs(saved["sign_test_p"] - p) < 1e-9
print("Khớp với kết quả công cụ distribution.py đã lưu.")
