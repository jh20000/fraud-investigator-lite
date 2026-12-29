# FraudInvestigator Lite

JB금융그룹 Fin:AI Challenge 예선 MVP를 바탕으로 한 카드 이상거래 조사 보조 프로토타입입니다. 실제 금융기관 FDS·API·DB와 연동하지 않으며, 최종 판단은 조사자가 수행합니다. 거래 자동 승인/차단은 제공하지 않습니다.

## 실행 방법

```bash
pip install -r requirements.txt
# 학습 완료 ZIP의 내용물을 model_assets/ 디렉터리에 압축 해제
# 예: python -m zipfile -e fraud_ml_integration.zip model_assets
streamlit run app.py
```

학습 모델, 거래 샘플 및 평가 자료는 공개 레포에 포함하지 않습니다. 로컬에서 준비한 파일을 model_assets/ 폴더에 두면 실제 ML 모드를 실행할 수 있습니다. 이 폴더는 .gitignore로 제외됩니다. 모델 파일이 없으면 기존 시연 모드가 기본으로 열립니다.

사이드바 실행 모드에서 **실제 ML 모델** 또는 **기존 시연 (샘플 점수)** 를 선택할 수 있습니다. 기존 시연은 고정된 샘플 점수 및 근거를 보여주는 원래 MVP입니다.

## 실제 ML 모델 (개인 재현)

- 공개 합성 카드 거래 데이터와 시간 기반 history/fit/validation/test 분리.
- 최근 30일 고객 통계 및 학습 이전 history의 가맹점 위험도 등 16개 피처.
- LightGBM 4.5.0, 검증 구간에서 선정한 임계값을 피처 명세에서 읽어 사용합니다.
- 전체 테스트 지표는 로컬 ml_metrics.csv에서 읽어 표시합니다.
- 12개 시연 거래의 미리 계산된 피처를 모델에 입력하여 실제 추론하고, 거래별 TreeSHAP 기여도를 표시합니다.
- 클래스 가중치가 적용된 점수는 보정된 확률이 아닙니다.

```text
app.py                     실행 모드 선택 및 기존 MVP
ml_demo.py                 실제 ML 시연 화면
ml_scorer.py               모델 로딩, 피처 검사 및 추론
model_assets/              로컬에만 설치 (Git 제외)
  model.txt                학습 모델 (model.txt.gz도 허용)
  feature_schema.json      피처 순서, 범주, 검증 임계값
  merchant_profile.csv     초기 history의 가맹점 통계
  demo_transactions.csv    합성 테스트 거래 12건의 피처
  demo_labels.csv          평가 전용 라벨 (추론에 미사용)
  ml_metrics.csv           검증 및 테스트 성능
tests/test_ml_inference.py  모델 재로딩 및 평가 라벨 비교 검증
```

## 검증

```bash
python -m unittest discover -s tests
```

## 다음 단계 및 한계

실제 ML 모드는 사전 계산된 피처로만 실시간 추론합니다. 원본 거래 데이터를 받아 30일 이력을 조회하고 피처를 계산하는 온라인 피처 생성기는 아직 미구현입니다. 기존 Rule 임계값은 KRW 기반의 샘플 로직이고 실제 학습 데이터의 입력 단위 및 모델 임계값과 달라 그대로 적용하지 않습니다. 따라서 실제 ML 모드에서는 검증된 ML 이진 분류만 표시하며 Rule/ML 조합 정책은 후속 검증 후 연결합니다.

기존 시연의 Evidence/Report는 하드코딩 샘플이고 실제 ML 모드에 RAG/LLM은 아직 연결되지 않았습니다. 12개 사례는 오탐·미탐·정상 탐지·사기 탐지 각 3건을 의도적으로 고른 사례이며 모델 성능은 별도의 전체 테스트 지표를 기준으로 합니다.
