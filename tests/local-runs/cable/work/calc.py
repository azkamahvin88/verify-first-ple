import math
P = 90e3; V = 400; pf = 0.9; length = 85
Ib = P / (math.sqrt(3) * V * pf)
table = {35: (158, 1.10), 50: (192, 0.86), 70: (238, 0.61), 95: (286, 0.45)}
chosen = None
for size in sorted(table):
    base, mv = table[size]
    Iz = base * 0.85 * 0.91
    if Iz >= Ib:
        chosen = (size, Iz, mv)
        break
size, Iz, mv = chosen
dV = mv * Ib * length / 1000
dV_pct = dV / V * 100
print(f"RESULT Ib = {Ib:.1f} A")
print(f"RESULT Iz = {Iz:.1f} A")
print(f"RESULT dV = {dV:.2f} V")
print(f"RESULT dV_pct = {dV_pct:.2f} pct")
print(f"Chosen cable: {size} mm2")
