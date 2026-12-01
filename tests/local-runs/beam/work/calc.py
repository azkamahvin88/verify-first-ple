L = 6.0
w = 12.0
Mmax = w * L ** 2 / 8
sigma_allow = 0.6 * 355
S_req = Mmax * 1e6 / sigma_allow / 1000
sections = [("UB 203x133x25", 230, 2340, 210),
            ("UB 254x146x31", 353, 4440, 280),
            ("UB 305x165x40", 557, 8500, 380)]
chosen = next(s for s in sections if s[1] >= S_req)
I = chosen[2] * 1e-8
E = 200e9
delta = 5 * 12000 * L ** 4 / (384 * E * I) * 1000
delta_limit = L / 240 * 1000
Vmax = w * L / 2
print(f"RESULT Mmax = {Mmax:.1f} kNm")
print(f"RESULT S_req = {S_req:.1f} cm3")
print(f"RESULT delta = {delta:.1f} mm")
print(f"RESULT delta_limit = {delta_limit:.1f} mm")
print(f"RESULT Vmax = {Vmax:.1f} kN")
print(f"RESULT shear_capacity = {chosen[3]:.1f} kN")
print(f"Chosen section: {chosen[0]}")
