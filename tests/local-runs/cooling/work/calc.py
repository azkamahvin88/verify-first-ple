Q = 850.0; cp = 4.18; dT = 5.0
m = Q / (cp * dT)
Qvol = m / 1000.0
results = {}
for name, H, eta, capex in [("A", 28, 0.68, 185000), ("B", 19, 0.72, 207000)]:
    P = 1000 * 9.81 * Qvol * H / eta / 1000
    kwh = P * 8760 * 0.62
    cost = kwh * 0.12
    lcc = capex + 25 * cost
    results[name] = (P, kwh, cost, lcc)
chosen = min(results, key=lambda k: results[k][3])
P, kwh, cost, lcc = results[chosen]
print(f"RESULT flow = {m:.1f} L/s")
print(f"RESULT pump = {P:.2f} kW")
print(f"RESULT annual_kwh = {kwh:.0f} kWh")
print(f"RESULT annual_cost = {cost:.0f} USD")
print(f"RESULT lcc = {lcc:.0f} USD")
print(f"Chosen option: {chosen}")
