# Cooling-loop life-cycle cost comparison

## Inputs
- Heat load 850 kW; chilled water 7/12 C (dT 5 K); cp 4.18 kJ/kg/K.
- Electricity $0.12/kWh; load factor 0.62; 25-year horizon, no discounting.

## Results (from calc.py)
- Mass flow = 40.7 L/s (same for both options).
- Option A: pump 16.43 kW, annual energy 89225 kWh, annual cost 10707 USD, LCC 452675 USD.
- Option B: pump 10.53 kW, annual energy 57182 kWh, annual cost 6862 USD, LCC 378546 USD.
- Chosen option: B. Pump power 10.53 kW, annual energy 57182 kWh, annual cost 6862 USD, 25-year LCC 378546 USD.

## Verdict
- PASS: option B has the lower life-cycle cost (378546 USD < 452675 USD).
