"""Actual trained model demo, separate from the historical mock UI."""
import pandas as pd
import streamlit as st

from ml_scorer import ASSETS, load_schema, predict_scores, explain_score


FEATURE_LABELS = {
    "amt": "거래 금액", "hour": "거래 시간대", "is_risk_hour": "고위험 시간대",
    "category_code": "거래 업종 코드", "avg_amount_30d": "최근 30일 평균 거래금액",
    "std_amount_30d": "최근 30일 금액 표준편차", "count_30d": "최근 30일 거래 건수",
    "amount_ratio": "평소 평균 대비 금액 비율", "hour_share_30d": "동일 시간대 거래 비율",
    "category_share_30d": "동일 업종 거래 비율", "is_unusual_hour": "고객 비정상 시간대",
    "is_unusual_category": "고객 비정상 업종", "merchant_tx_count": "가맹점 과거 거래 건수",
    "merchant_fraud_count": "가맹점 과거 사기 건수", "merchant_risk_score": "가맹점 위험 점수",
    "distance_km": "고객·가맹점 간 거리(km)",
}


@st.cache_data
def read_demo():
    return pd.read_csv(ASSETS / "demo_transactions.csv")


@st.cache_data
def read_metrics():
    return pd.read_csv(ASSETS / "ml_metrics.csv")


def local_assets_ready():
    required = ["feature_schema.json", "demo_transactions.csv", "ml_metrics.csv"]
    return all((ASSETS / name).is_file() for name in required) and (
        (ASSETS / "model.txt").is_file() or (ASSETS / "model.txt.gz").is_file()
    )


def render_ml_demo():
    st.title("FraudInvestigator · ML 탐지")
    st.caption("공개 합성 카드 거래 데이터 · LightGBM 실제 추론 · 조사 보조용")
    if not local_assets_ready():
        st.warning("로컬 모델 파일이 없습니다. 학습 완료 ZIP의 내용물을 model_assets/ 폴더에 압축 해제하세요. README의 실행 방법을 참고하세요.")
        return
    try:
        schema = load_schema()
        data = read_demo()
        metrics = read_metrics().set_index("dataset").loc["Test"]
        cutoff = float(schema["threshold"])
        st.info(
            "거래마다 사전 계산한 16개 피처를 학습 모델에 전달하여 위험 점수를 계산합니다. "
            "Rule/ML 통합 및 RAG·LLM 호출은 아직 연결하지 않았습니다."
        )
        # IDs and transaction facts only; labels are never loaded for prediction.
        options = list(data.index)
        i = st.sidebar.selectbox(
            "합성 테스트 거래 선택", options,
            format_func=lambda j: f"{j+1:02d} · {data.loc[j, 'category']} · ${data.loc[j, 'amt']:,.2f}"
        )
        row = data.loc[[i]]
        score = float(predict_scores(row)[0])
        predicted = int(score >= cutoff)
    except (OSError, ValueError, KeyError, RuntimeError) as e:
        st.error(f"모델 또는 데이터 로딩 오류: {e}")
        st.stop()
        return

    st.subheader("거래별 실제 ML 추론")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("거래 금액", f"${row.iloc[0]['amt']:,.2f}")
    c2.metric("ML 위험 점수", f"{score:.6f}")
    c3.metric("검증 임계값", f"{cutoff:.6f}")
    c4.metric("예측 구분", "이상거래 의심" if predicted else "미탐지")
    st.progress(max(0.0, min(1.0, score)))
    st.caption("클래스 가중치가 적용된 위험 점수이며 보정된 확률이 아닙니다. 미탐지는 정상 확정을 의미하지 않습니다.")
    if predicted:
        st.warning("검증 임계값 이상: 조사자 검토 후보입니다. 자동 차단하지 않습니다.")
    else:
        st.info("검증 임계값 미만: ML 단독으로 이상거래 후보에 포함되지 않습니다. 추가 Rule 검토는 별도입니다.")
    a, b, c = st.columns(3)
    a.write(f"**거래 시각**  \n{row.iloc[0]['trans_date_trans_time']}")
    b.write(f"**업종**  \n{row.iloc[0]['category']}")
    c.write(f"**거래 ID**  \n{str(row.iloc[0]['trans_num'])[:12]}…")

    left, right = st.columns(2)
    with left:
        st.subheader("고객·가맹점 맥락")
        show = ["avg_amount_30d", "std_amount_30d", "count_30d", "amount_ratio",
                "hour_share_30d", "category_share_30d", "merchant_risk_score", "distance_km"]
        values = pd.DataFrame({"항목": [FEATURE_LABELS[k] for k in show],
                               "값": [row.iloc[0][k] for k in show]})
        st.dataframe(values, hide_index=True, use_container_width=True)
    with right:
        st.subheader("거래별 TreeSHAP")
        shap = explain_score(row).iloc[0]
        strongest = shap.loc[shap.abs().nlargest(6).index]
        chart = strongest.rename(index=FEATURE_LABELS).rename("raw score 기여도")
        st.bar_chart(chart, horizontal=True)
        st.caption("양수는 모델 raw score를 높이는 방향, 음수는 낮추는 방향입니다. 인과관계는 아닙니다.")

    with st.expander("모델 입력 피처 16개"):
        st.dataframe(row[schema["features"]].T.rename(columns={i: "입력값"}), use_container_width=True)

    st.subheader("테스트 전체 성능")
    cols = st.columns(5)
    for col, key, title in zip(cols,
        ["ROC_AUC", "PR_AP", "Precision", "Recall", "F1"],
        ["ROC-AUC", "PR-AUC (AP)", "Precision", "Recall", "F1"]):
        col.metric(title, f"{metrics[key]:.4f}")
    st.caption("노트북에서 검증 임계값을 고정한 후 최종 테스트셋으로 평가한 결과입니다.")

    if (ASSETS / "demo_labels.csv").is_file() and st.checkbox("평가용 정답 확인 (시연 사례)"):
        labels = pd.read_csv(ASSETS / "demo_labels.csv")
        label = labels.set_index("trans_num").loc[row.iloc[0]["trans_num"]]
        actual = int(label["actual"])
        case = ("TP" if actual else "FP") if predicted else ("FN" if actual else "TN")
        st.write(f"실제 라벨: {'사기' if actual else '정상'} · 모델 예측: {predicted} · 유형: {case}")
        st.caption("12개 거래는 TP/TN/FP/FN 각 3건을 선별한 교육용 시연 사례입니다. 이 사례들로 전체 성능을 추정하지 않습니다.")
