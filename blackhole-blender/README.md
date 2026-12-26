# 블랙홀 쇼츠 — 블렌더(Cycles) 룩 테스트

1. `pip install bpy numpy`
2. `g++ -O3 -march=native -ffast-math -fopenmp -std=c++20 sky.cpp -o sky && ./sky` (블랙홀 하늘 → `sky.raw`)
3. `python3 look.py 720 1280 72 out.png` (4코어 CPU에서 약 3분)
