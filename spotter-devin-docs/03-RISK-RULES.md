# 03 Risk rules exact

Wind mph: <25 low, 25-34 moderate, 35-44 high, 45-54 severe, >=55 no-travel.
Rain in/hr: <0.10 low, 0.10-0.25 moderate, 0.25-0.50 high, 0.50-1.00 severe, >1.00 no-travel.
Snow in/hr: <0.5 low, 0.5-1.0 moderate, 1.0-2.0 high, 2.0-3.0 severe, >3.0 no-travel.
Checkpoint risk = worst of three, then load:
- wind >=55: no-travel any load
- 45-54 mph and load >30000 lb: no-travel
- 35-44 mph and load >40000 lb: severe

Tests every boundary: wind 24.9/25,34.9/35,44.9/45,54.9/55; rain 0.09/0.10,0.25,0.50,1.00/1.01; snow 0.49/0.5,1.0,2.0,3.0/3.01; loads 30000/30001,40000/40001.
Show test output after Step 1, do not proceed if red.
