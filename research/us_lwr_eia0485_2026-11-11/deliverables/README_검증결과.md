# 미국 경수로 실적 건설비 (EIA-0485) — 통계 보정 모델용 학습 데이터

`POST /api/process-training-csv` → `POST /api/estimate-statistical`에 바로 넣을 수 있는, 독립 프로젝트 단위의 실제 건설비 자료입니다. 기존 `inputs/reference_costs`의 계정별 CSV는 한 원자로의 내역이라 학습 데이터로 쓸 수 없습니다.

## 출처

- U.S. Energy Information Administration, *An Analysis of Nuclear Power Plant Construction Costs*, DOE/EIA-0485, 1986.
- 원문: <https://www.osti.gov/servlets/purl/6071600> (목록: <https://www.osti.gov/biblio/6071600>)
- 내려받은 PDF SHA256: `a6b814c7f1be75765f4dc33cf228617ae312973f1ea6122299bf62a2234e75dd` (148쪽, 2026-11-11 내려받음)
- Table C2 "Data Base Used in the Analysis of Actual Costs": 인쇄 109쪽 / PDF 130쪽
- Table 1 "Ranking of Plants ... Real Overnight Construction Costs": 인쇄 15–16쪽 / PDF 35–36쪽

## 파일

| 파일 | 내용 |
| --- | --- |
| `EIA0485_table_C2_transcription.csv` | Table C2의 75기 전체. 용량, 착공일, 상업운전일, 1982년 불변 USD 비용, Table 1 대조 결과, 비용 상태, 호기 배분 여부 |
| `US_LWR_realized_overnight_1982USD_training.csv` | 위에서 실적 비용인 67기만 뽑은 학습용 CSV (앱의 학습 열 구성) |

- 금액: Table C2의 "Constant 1982 Dollars"(천 달러)를 달러로 변환. AFUDC(건설 중 자금 비용) 제외인 overnight 비용입니다.
- `cost_index`는 모두 `1`입니다. EIA가 이미 1982년 불변 달러로 환산했으므로 추가 지수 보정을 하지 않았습니다. 앱에서 기준·목표 지수를 `1`로 두면 결과는 1982년 USD입니다.
- `technology`는 `US commercial LWR`입니다. 원문 표에 PWR/BWR 구분이 없어 나누지 않았습니다.

## 검증

1. **표 간 대조**: Table C2의 비용 ÷ 용량을 Table 1에 따로 인쇄된 USD/kWe와 비교했습니다. 75기 중 74기가 소수 둘째 자리까지 일치합니다.
2. **원문 불일치 1건**: Byron 2는 Table C2 기준 1,389.78, Table 1 인쇄값 1,398.77 USD/kWe입니다. 두 쪽 모두 확대 이미지로 확인한 원문 자체의 차이입니다. Table C2 값을 그대로 두고 `source_discrepancy`로 표시했습니다.
3. **실적이 아닌 8기 제외**: 각주 b가 붙은 Beaver Valley 2, Braidwood 1, Clinton 1, Shearon Harris 1, Hope Creek 1, Millstone 3, Nine Mile Point 2, River Bend 1은 약 90% 완공 시점의 추정 비용입니다(원문 Table ES1/2 각주). 학습 파일에서 뺐습니다.
4. **요약 통계 대조**: 67기의 log(USD/kWe) 평균 6.988·표준편차 0.522, log(MWe) 평균 6.866·표준편차 0.199. 원문 Table C4는 7.003·0.510, 6.868·0.191입니다. 가깝지만 일치하지는 않습니다. C4의 이진 변수 평균은 표본 66기와 맞아떨어져 회귀 표본이 1기 다를 가능성이 있으나, 어느 호기인지는 확인하지 못했습니다.

## 한계

- **호기 배분 7기**: Browns Ferry 1–3(40-30-30), Salem 1–2, Sequoyah 1–2(55-45)는 EIA가 발전소 합계를 호기별로 나눈 값입니다(원문 부록 C). 독립된 호기 실적이 아닙니다. 전사 파일의 마지막 열로 걸러낼 수 있습니다.
- Byron 2와 Palo Verde 2는 상업운전일이 1986년인데 각주 b가 없습니다. 원문 표기를 따랐습니다.
- 1966–1977년 착공한 미국 경수로만 다룹니다. 다른 노형, 다른 나라, 최근 사업에는 그대로 적용할 수 없습니다.
- 1982년 불변 달러 환산 방법(Handy-Whitman 지수 등)은 EIA의 것이며 여기서 재검증하지 않았습니다.

## 앱 모델에 넣어 본 결과 (2026-11-11)

용량만으로 비용을 설명하는 현재 모델(`log_capacity_cost_regression_v1`)의 한 건씩 빼고 예측하는 검증 결과입니다.

| 표본 | 건수 | 용량 지수 | 검증 MAPE | 중앙 오차 | 최대 오차 | 용량 없이 평균만 쓴 MAPE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 실적 전체 | 67 | 1.83 | 43.5% | 32.7% | 205% | 55.4% |
| 배분 7기 제외 | 60 | 2.02 | 41.8% | 32.3% | 232% | 58.2% |
| 1966–69 착공 | 37 | 0.92 | 34.2% | 20.8% | 117% | 37.4% |
| 1970–77 착공 | 30 | 1.87 | 34.5% | 22.9% | 117% | 41.7% |

- 1966–69 착공분으로 맞춘 뒤 1970–77 착공분을 예측하면 MAPE 42.5%, 평균 −42.0%로 거의 전부 과소 예측입니다.
- 착공 연도만으로 log(USD/kWe) 분산의 40%가 설명됩니다(R² 0.40). 용량과 log(총비용)의 R²는 0.35입니다.
- 전체 표본의 용량 지수 1.83은 규모의 불경제를 뜻한다고 볼 수 없습니다. 나중에 착공한 호기가 더 크고 더 비쌌기 때문에 시간 효과가 용량에 섞여 들어간 값입니다. 착공 시기로 나누면 지수가 0.92와 1.87로 크게 달라집니다.
