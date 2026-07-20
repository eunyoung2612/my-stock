import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta

# ------------------------------------------------------------
# 기본 설정
# ------------------------------------------------------------
st.set_page_config(
    page_title="Global Stock Dashboard",
    page_icon="📈",
    layout="wide",
)

# ------------------------------------------------------------
# 종목/지수 목록 (야후 파이낸스 티커 기준)
# ------------------------------------------------------------
TICKERS = {
    # 미국 대형주
    "Apple (AAPL)": "AAPL",
    "Microsoft (MSFT)": "MSFT",
    "Alphabet/Google (GOOGL)": "GOOGL",
    "Amazon (AMZN)": "AMZN",
    "NVIDIA (NVDA)": "NVDA",
    "Tesla (TSLA)": "TSLA",
    "Meta (META)": "META",
    # 한국
    "삼성전자 (005930.KS)": "005930.KS",
    "SK하이닉스 (000660.KS)": "000660.KS",
    # 일본
    "Toyota (7203.T)": "7203.T",
    "Sony (6758.T)": "6758.T",
    # 유럽
    "ASML (ASML.AS)": "ASML.AS",
    "LVMH (MC.PA)": "MC.PA",
    "SAP (SAP.DE)": "SAP.DE",
    # 중국/홍콩
    "Alibaba (9988.HK)": "9988.HK",
    "Tencent (0700.HK)": "0700.HK",
}

INDICES = {
    "S&P 500 (^GSPC)": "^GSPC",
    "Nasdaq (^IXIC)": "^IXIC",
    "Dow Jones (^DJI)": "^DJI",
    "KOSPI (^KS11)": "^KS11",
    "Nikkei 225 (^N225)": "^N225",
    "FTSE 100 (^FTSE)": "^FTSE",
    "DAX (^GDAXI)": "^GDAXI",
    "Hang Seng (^HSI)": "^HSI",
}

# ------------------------------------------------------------
# 데이터 로딩 (캐시 사용, 429 등 오류 대비)
# ------------------------------------------------------------
@st.cache_data(ttl=900, show_spinner=False)
def load_price_history(ticker: str, start: datetime, end: datetime) -> pd.DataFrame:
    try:
        df = yf.download(ticker, start=start, end=end, progress=False)
        if df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=900, show_spinner=False)
def load_snapshot(ticker: str) -> dict:
    try:
        info = yf.Ticker(ticker).fast_info
        price = info.get("last_price")
        prev_close = info.get("previous_close")
        if price is None or prev_close is None:
            return {}
        change = price - prev_close
        change_pct = (change / prev_close) * 100 if prev_close else 0
        return {
            "price": price,
            "prev_close": prev_close,
            "change": change,
            "change_pct": change_pct,
        }
    except Exception:
        return {}


# ------------------------------------------------------------
# 사이드바
# ------------------------------------------------------------
st.sidebar.title("설정")

category = st.sidebar.radio("종류 선택", ["개별 종목", "주요 지수"], horizontal=True)
options_dict = TICKERS if category == "개별 종목" else INDICES

selected_labels = st.sidebar.multiselect(
    "종목/지수를 선택하세요 (여러 개 가능)",
    list(options_dict.keys()),
    default=list(options_dict.keys())[:3],
)

period_map = {
    "1개월": 30,
    "3개월": 90,
    "6개월": 180,
    "1년": 365,
    "3년": 365 * 3,
}
period_label = st.sidebar.selectbox("조회 기간", list(period_map.keys()), index=2)
end_date = datetime.today()
start_date = end_date - timedelta(days=period_map[period_label])

normalize = st.sidebar.checkbox("수익률 기준 비교 (시작일=100)", value=True)

st.sidebar.caption(
    "데이터 출처: Yahoo Finance (yfinance). "
    "무료 데이터 특성상 지연되거나 일시적으로 조회가 안 될 수 있습니다."
)

# ------------------------------------------------------------
# 본문
# ------------------------------------------------------------
st.title("📈 글로벌 주요 주식 대시보드")
st.caption(f"기준일: {end_date.strftime('%Y-%m-%d')} · 조회 기간: {period_label}")

if not selected_labels:
    st.info("왼쪽 사이드바에서 종목 또는 지수를 하나 이상 선택하세요.")
    st.stop()

selected_tickers = {label: options_dict[label] for label in selected_labels}

# ------------------------------------------------------------
# 요약 카드 (현재가/등락률)
# ------------------------------------------------------------
st.subheader("현재가 요약")
cols = st.columns(len(selected_tickers))
for col, (label, ticker) in zip(cols, selected_tickers.items()):
    snap = load_snapshot(ticker)
    with col:
        if snap:
            col.metric(
                label=label,
                value=f"{snap['price']:.2f}",
                delta=f"{snap['change']:.2f} ({snap['change_pct']:.2f}%)",
            )
        else:
            col.metric(label=label, value="조회 실패", delta=None)

st.divider()

# ------------------------------------------------------------
# 가격 추이 차트 (Plotly)
# ------------------------------------------------------------
st.subheader("가격 추이" if not normalize else "수익률 비교 (시작일 = 100)")

fig = go.Figure()
data_found = False

for label, ticker in selected_tickers.items():
    df = load_price_history(ticker, start_date, end_date)
    if df.empty or "Close" not in df.columns:
        continue
    data_found = True
    series = df["Close"].dropna()
    if normalize:
        series = series / series.iloc[0] * 100
    fig.add_trace(
        go.Scatter(
            x=series.index,
            y=series.values,
            mode="lines",
            name=label,
        )
    )

if not data_found:
    st.warning("선택한 종목의 데이터를 불러오지 못했습니다. 잠시 후 다시 시도해주세요.")
else:
    fig.update_layout(
        height=550,
        hovermode="x unified",
        xaxis_title="날짜",
        yaxis_title=("지수 (시작일=100)" if normalize else "종가"),
        legend_title_text="종목",
        margin=dict(l=20, r=20, t=30, b=20),
    )
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# ------------------------------------------------------------
# 상세 데이터 테이블
# ------------------------------------------------------------
st.subheader("상세 데이터 (최근 10거래일)")
for label, ticker in selected_tickers.items():
    df = load_price_history(ticker, start_date, end_date)
    if df.empty:
        continue
    with st.expander(label):
        show_cols = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in df.columns]
        st.dataframe(
            df[show_cols].tail(10).sort_index(ascending=False),
            use_container_width=True,
        )

st.caption(
    "본 대시보드는 투자 참고용 정보이며 투자 판단의 근거로 사용할 수 없습니다. "
    "실제 투자 결정은 별도의 검증을 거치시기 바랍니다."
)
