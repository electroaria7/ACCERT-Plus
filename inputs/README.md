# 검증된 원자로 비용 입력 파일

첨부 MSBR·AHTR CSV와 같은 열 구성으로 만든 앱 실행용 입력입니다. 모든 금액은 **파일명에 표시한 기준연도의 USD**이며, 현재 가격으로 환산하지 않았습니다. 비용 범위와 기준연도가 달라 아래 총액만으로 원자로의 경제성 순위를 매길 수 없습니다.

## 파일과 확인된 계산 결과

| 파일 | 앱 Source model 선택 | 기준연도 | 데이터 행 | 세부 항목 합계 (USD) | 원문 총액 − 세부 합계 |
| --- | --- | ---: | ---: | ---: | ---: |
| [MSBR_direct_base_1970USD.csv](reference_costs/MSBR_direct_base_1970USD.csv) | MSBR | 1970 | 95 | 138,307,000 | 0¹ |
| [AHTR_direct_2011USD.csv](reference_costs/AHTR_direct_2011USD.csv) | AHTR | 2011 | 43 | 2,390,848,619 | 1 |
| [PWR12_BE_direct_2011USD.csv](reference_costs/PWR12_BE_direct_2011USD.csv) | AHTR | 2011 | 43 | 2,170,982,956 | 1 |
| [PWR12_BE_components_2011USD.csv](reference_costs/PWR12_BE_components_2011USD.csv) | AHTR | 2011 | 50 | 2,170,982,955 | 2 |
| [MHTGR_SC_direct_1992USD.csv](reference_costs/MHTGR_SC_direct_1992USD.csv) | AHTR | 1992 | 8 | 853,230,000 | 0 |

¹ MSBR 기본 입력의 확인 총액은 원문의 예비비·예비품 반영 전 계정 21–26 소계를 합산한 값입니다. 원문에 제시된 최종 직접공사비를 뜻하지 않습니다.

PWR·MHTGR 파일에서 **AHTR 선택은 6열 CSV 파서 선택**을 뜻합니다. 해당 원자로를 AHTR로 분류한 것이 아닙니다. PWR 상세 파일과 요약 파일은 같은 참조 원자로의 두 표현이므로 합치거나 독립된 프로젝트로 세지 않습니다. 1–2달러 차이는 그대로 기록했으며 앱의 반올림 허용오차 내에서 통과합니다.

## 입력 방법

1. 앱의 `cost_models.html` → **1. Input analysis**에서 위 표의 Source model을 선택합니다.
2. `reference_costs` 폴더의 CSV를 선택하고 **Load and reconcile**을 누릅니다.
3. 표시되는 `Retained detail total`을 위 표와 비교합니다. 상위 계정·소계·총액 행은 중복 합산하지 않습니다.
4. **2. Scenario estimate**에서 동일 조건 계산을 확인하려면 Currency=`USD`, 두 기준연도는 파일의 기준연도, 비용 지수는 각각 `1`, 비용 배수는 모두 `1`로 둡니다. 범위는 MSBR 기본 파일만 `Custom equipment / scope`, 나머지는 `Direct construction only`입니다. 두 출력 용량을 모두 비워 두어도 원래 총액을 재현합니다.

파일별 출처·페이지·예상 결과·정확한 API 시나리오 설정은 [manifest.json](manifest.json)에 있습니다. CSV 자체에는 원래 열 외의 메타데이터를 추가하지 않았습니다. UTF-8 BOM, 쉼표 구분, CRLF 줄바꿈이며, 비용 구성 미공개 값은 빈칸, 원문에 명시된 0은 `0`으로 유지했습니다.

MSBR 열:

```csv
Account No.,Item,Materials (dollars),Labor (dollars),Total (dollars)
```

나머지 파일의 열:

```csv
Account,Account Description,Factory Cost,Site Labor Cost,Site Material Cost,Total Cost
```

## 비용 범위와 원자료

- **MSBR:** [ORNL-4541, Appendix D, Table D.1](https://www.osti.gov/servlets/purl/4030941), 인쇄 177–180쪽. 1970년 1월 가격, 계정 21–26의 예비비·예비품 반영 전 직접비입니다. 토지·간접비·금융비용을 제외합니다. 원문의 천 달러 단위는 달러로 변환했습니다. 계정 오기 225.3→226.3 및 터빈 계측·제어의 누락 계정 236을 원문에 맞췄습니다. 행 배치는 첨부 CSV를 따랐습니다. 원문에서 별도의 소계 행으로 제시된 금액은 해당 상위 계정 행(21, 22, 221, 222, 224, 225, 226, 23, 234, 235, 24, 25)에 옮겨 적었고, 계정 218·231의 소계 행에는 계정 번호를 붙였습니다. 계정 212와 26의 소계는 계정 번호 없이 별도 행(`,Subtotal for account 212`, `,Subtotal for account 26`)으로 두었습니다. 입력 파일에서는 `218,Subtotal for account 218` 행이 218A–218D 앞에 있으나, 연구 전사본에서는 소계가 218D 뒤에 옵니다. 계정 231의 행 이름은 입력 파일에서 `Subtotal account 231`이고, 연구 전사본에서는 `Subtotal for account 231`입니다. 옮겨 적은 금액은 원문 소계와 같습니다.
- **AHTR / PWR12 BE:** [ORNL/TM-2011/364](https://info.ornl.gov/sites/publications/files/Pub32466.pdf), Table 49 및 상세 Tables 8–47. 2011년 가격의 직접비이며 간접비·예비비·시뮬레이터·초기 연료를 포함하지 않습니다. AHTR 수치는 보고서의 예시적 설계 조정치로, 합계 검증 통과가 실제 건설비 추정의 타당성을 보증하지 않습니다. BE는 better experience입니다. 계정 233은 응축 계통, 234는 급수 가열 계통입니다.
- **MHTGR-SC:** [DOE-HTGR-90365 Rev. 0, Table 3-13(c)](https://digital.library.unt.edu/ark:/67531/metadc1396066/m2/1/high_res_d/10198837.pdf), 인쇄 3-32쪽 / PDF 100쪽. 1992년 1월 가격의 Target/NOAK 직접비 계정 20–26으로 토지를 포함합니다. 간접비·예비비·건설 중 이자를 제외합니다. 백만 달러를 달러로 변환했습니다. 원문 내 순출력 692/693 MWe 차이 때문에 출력은 지정하지 않았습니다.

## 의도적으로 실패해야 하는 입력

[MSBR_reported_direct_1970USD_mismatch.csv](validation_cases/MSBR_reported_direct_1970USD_mismatch.csv)는 원문의 최종 직접비를 그대로 둔 검증용 파일입니다. 일반 참조 입력으로 사용하지 않습니다.

- 최종 계정 합계: **152,186,000 USD**
- 원문 제시 총액: **152,305,000 USD**
- 미해결 차이: **119,000 USD**
- 계정 25의 구성비 합계와 제시 총액도 **6,000 USD** 차이가 있습니다.

업로드와 진단은 성공해야 하지만, 시나리오 계산은 `HTTP 400 / Reference data is not reconciled`로 차단되어야 합니다. 원문 불일치를 임의의 보정 항목으로 상쇄하지 않았습니다.

## 수행한 테스트와 재현

2026-10-14 실행 결과: **Python 91개 통과(새 입력 관련 19개 포함), JavaScript 14개 통과**. 여섯 파일 모두 실제 HTTP 서버에서 업로드·지표·차트·동일 조건 시나리오를 확인했습니다. 일반 입력 5개는 `HTTP 200`, 오류 사례 1개는 예상한 `HTTP 400`으로 통과했습니다. 원본 열 구성, 누락값과 0 구별, 실제 프런트엔드 CSV 내보내기 후 재업로드의 행·합계·검증 상태 보존도 확인했습니다.

2026-11-12(현지 시각, UTC 기준 2026-11-13) 재확인: 현재 코드에서 Python·JavaScript 자동 테스트가 모두 통과했고, 여섯 파일을 실제 HTTP 서버에 다시 올려 같은 금액과 상태(일반 입력 5개 `HTTP 200`, 오류 사례 1개 `HTTP 400`)를 확인했습니다. [test_results.json](test_results.json)은 이 재확인 결과입니다. 위 테스트 개수는 2026-10-14 당시 기록이며, 개수는 코드와 함께 바뀌므로 아래 명령의 출력이 기준입니다.

테스트 중 `Total direct costs`가 비용 행으로 더해져 합계가 두 배가 되는 파서 문제를 수정했습니다. 원문 계정 233·234의 하위 분류도 설명에 맞게 처리하도록 수정했습니다.

브라우저 미리보기의 열기·이동·화면 조회가 반복 실패하여 실제 화면 조작 검증은 완료하지 못했습니다. API 및 JavaScript 자동 검증 결과는 위와 같습니다.

[test_results.json](test_results.json)은 실제 HTTP 응답, 파일별 SHA-256, 금액 비교와 차단 결과를 담습니다. 프로젝트 루트에서 재실행합니다.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
node --test frontend/tests/api-client.test.cjs frontend/tests/cost-models.test.cjs
```

실행 중인 서버에 파일을 재업로드해 확인하려면 아래 두 명령을 각각 다른 터미널에서 실행합니다. 해당 포트에 이미 이 버전의 서버가 실행 중이면 첫 명령은 생략합니다.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.api_server:app --host 127.0.0.1 --port 8001
.\.venv\Scripts\python.exe backend/verify_reference_inputs.py --base-url http://127.0.0.1:8001
```

검증 스크립트는 결과를 기본적으로 Git이 추적하지 않는 `outputs/test_results.json`에 씁니다. 게시된 `test_results.json`을 바꾸려면 `--output inputs/test_results.json`을 지정하고, 이어서 `SHA256SUMS.txt`와 ZIP을 다시 만들어야 합니다.

파일 무결성은 이 폴더에서 `sha256sum -c SHA256SUMS.txt`로 확인할 수 있습니다. `SHA256SUMS.txt`는 BOM 없는 UTF-8입니다.

이 입력들은 비용 계정 분석 및 참조 시나리오용입니다. 독립 프로젝트 실적에 대한 통계 학습, LCOE 또는 투자수익률 검증 데이터는 아닙니다.
