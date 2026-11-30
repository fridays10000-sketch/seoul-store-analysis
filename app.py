import os
import requests
# ============================================================
# 서울시 3대 업종 상권분석 스트림릿 웹앱
# (403 에러 없는 Plotly open-street-map 완벽 적용 버전)
# ============================================================
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="서울 3대 업종 상권분석", page_icon="📊", layout="wide")

BIZ = ["부동산 중개업", "의류 소매업", "음식점업"]
COLOR = {"부동산 중개업": "#2a78d4", "의류 소매업": "#d6457a", "음식점업": "#e08a1e"}
ICON = {"부동산 중개업": "🏠", "의류 소매업": "👕", "음식점업": "🍚"}
GRAY = "#c9cdd3"

@st.cache_data
def load_data():
    store = pd.read_csv("store.csv.gz", encoding="utf-8-sig", low_memory=False)
    rank = pd.read_csv("서울시_업종별_자치구_분석.csv", encoding="utf-8-sig")
    return store, rank

try:
    store, rank = load_data()
except FileNotFoundError:
    st.error("CSV 파일이 없어요. 이전 단계 코드를 먼저 실행해서 "
             "'서울시_3대업종_전처리.csv', '서울시_업종별_자치구_분석.csv'를 만들어 주세요.")
    st.stop()

# ---------------- 사이드바 ----------------
st.sidebar.title("📊 서울 상권분석")
page = st.sidebar.radio("페이지 선택", ["홈"] + BIZ,
                        format_func=lambda p: "🏙️ 홈" if p == "홈" else f"{ICON[p]} {p}")
st.sidebar.caption("자료: 소상공인시장진흥공단 상가(상권)정보")

# ---------------- 홈 ----------------
if page == "홈":
    st.title("🏙️ 서울시 3대 업종 상권분석")
    st.write("부동산 중개업, 의류 소매업, 음식점업 점포가 서울 어느 자치구에 많이 모여 있는지 보여줘요.")

    cols = st.columns(4)
    cols[0].metric("3대 업종 전체 점포", f"{len(store):,}개")
    for i, biz in enumerate(BIZ):
        cols[i + 1].metric(f"{ICON[biz]} {biz}", f"{(store['분석업종'] == biz).sum():,}개")

    st.subheader("업종별 TOP 3 자치구")
    top3 = rank[rank["순위"] <= 3].copy()
    table = top3.pivot(index="순위", columns="분석업종", values="시군구명")[BIZ]
    table.index = [f"{i}위" for i in table.index]
    st.table(table)

    st.subheader("업종별 TOP 3 상세")
    st.dataframe(top3[["분석업종", "순위", "시군구명", "점포수", "비율(%)"]],
                 hide_index=True, use_container_width=True)

# ---------------- 업종 페이지 ----------------
else:
    biz = page
    st.title(f"{ICON[biz]} {biz}")
    r = rank[rank["분석업종"] == biz].sort_values("순위")
    s = store[store["분석업종"] == biz]
    st.caption(f"서울 전체 {biz} 점포: {len(s):,}개")

    # 1) TOP 3 지표
    cols = st.columns(3)
    for col, (_, row) in zip(cols, r.head(3).iterrows()):
        col.metric(f"{row['순위']}위 · {row['점포수']:,}개 ({row['비율(%)']}%)", row["시군구명"])

    # 2) 25개 자치구 가로 막대
    st.subheader("자치구별 점포 수")
    t = r.sort_values("점포수")
    fig = go.Figure(go.Bar(x=t["점포수"], y=t["시군구명"], orientation="h",
                           marker_color=[COLOR[biz] if x <= 3 else GRAY for x in t["순위"]],
                           text=t["점포수"].map("{:,.0f}".format), textposition="outside",
                           cliponaxis=False))
    fig.update_layout(height=720, xaxis_title="점포 수", plot_bgcolor="white",
                      margin=dict(l=10, r=50, t=20, b=30))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("색칠된 막대가 TOP 3 자치구예요.")

    # 3) TOP 3 자치구별 행정동 TOP 5
    st.subheader("TOP 3 자치구의 행정동 TOP 5")
    tabs = st.tabs([f"{row['순위']}위 {row['시군구명']}" for _, row in r.head(3).iterrows()])
    for tab, gu in zip(tabs, r.head(3)["시군구명"]):
        with tab:
            d = (s[s["시군구명"] == gu].groupby("행정동명").size().reset_index(name="점포수")
                 .sort_values(["점포수", "행정동명"], ascending=[False, True]).head(5))
            c1, c2 = st.columns([1, 2])
            c1.dataframe(d, hide_index=True, use_container_width=True)
            f2 = px.bar(d.sort_values("점포수"), x="점포수", y="행정동명", orientation="h",
                        text="점포수", color_discrete_sequence=[COLOR[biz]])
            f2.update_traces(textposition="outside", cliponaxis=False)
            f2.update_layout(height=300, plot_bgcolor="white", yaxis_title="",
                             margin=dict(l=10, r=40, t=10, b=30))
            c2.plotly_chart(f2, use_container_width=True)

    # 4) 지도 (403 Forbidden 에러가 전혀 없는 px.scatter_mapbox open-street-map 버전)
    st.subheader("점포 위치 지도")
    only_top3 = st.checkbox("TOP 3 자치구만 보기", value=False)
    m = s.dropna(subset=["위도", "경도"])
    if only_top3:
        m = m[m["시군구명"].isin(r.head(3)["시군구명"])]
    if len(m) > 5000:
        m = m.sample(5000, random_state=42)

    fig_map = px.scatter_mapbox(m, lat="위도", lon="경도",
                                 hover_name="상호명",
                                 hover_data={"시군구명": True, "행정동명": True, "위도": False, "경도": False},
                                 zoom=10, height=600, opacity=0.6)
    fig_map.update_traces(marker=dict(color=COLOR[biz], size=6))
    fig_map.update_layout(mapbox_style="open-street-map",
                          margin=dict(l=0, r=0, t=0, b=0))

    st.plotly_chart(fig_map, use_container_width=True)
    st.caption(f"표시된 점포 수: {len(m):,}개 (최대 5,000개 임의 추출)")
import os
import requests

API_URL = "https://apis.data.go.kr/B553077/api/open/sdsc2/storeListInDong"

DISTRICT_CODES = {
    "강남구": "11680",
    "서초구": "11650",
    "송파구": "11710",
    "중구": "11140",
    "마포구": "11440",
}


def matches_industry(store, industry):
    large = store.get("indsLclsNm") or ""
    middle = store.get("indsMclsNm") or ""
    small = store.get("indsSclsNm") or ""

    if industry == "부동산 중개업":
        return large == "부동산" and small == "부동산 중개/대리업"

    if industry == "의류 소매업":
        return "소매" in large and "의류" in small

    if industry == "음식점업":
        return (
            "음식" in large
            and not any(word in middle for word in ("비알코올", "주점"))
            and not any(
                word in small for word in ("카페", "커피", "주점", "호프", "맥주")
            )
        )

    return False


@st.cache_data(ttl=600, show_spinner=False)
def fetch_matching_stores(district_code, industry):
    matches = []
    page_number = 1
    page_size = 1000

    while True:
        response = requests.get(
            API_URL,
            params={
                "serviceKey": os.environ["DATA_GO_KR_KEY"].strip(),
                "divId": "signguCd",
                "key": district_code,
                "pageNo": page_number,
                "numOfRows": page_size,
                "type": "json",
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        body = data.get("body")

        if str(data.get("header", {}).get("resultCode")) != "00" or not isinstance(body, dict):
            raise ValueError("API 응답 오류")

        items = body.get("items") or []
        for store in items:
            if (
                str(store.get("signguCd")) == district_code
                and matches_industry(store, industry)
            ):
                matches.append(store)
                if len(matches) == 20:
                    return matches

        total = int(body.get("totalCount") or 0)
        if not items or page_number * page_size >= total:
            return matches

        page_number += 1


if page in BIZ:
    st.subheader(f"{page} 점포 조회")

    # 현재 업종 페이지의 순위표에서 TOP 3 자치구를 가져옵니다.
    top3_districts = r.sort_values("순위").head(3)["시군구명"].tolist()
    district = st.selectbox(
        "조회할 TOP 3 자치구",
        top3_districts,
        key=f"api_district_{page}",
    )

    if st.button("점포 조회", key=f"api_search_{page}"):
        district_code = DISTRICT_CODES.get(district)

        if not district_code:
            st.error("이 자치구의 조회 코드가 등록되어 있지 않아요.")
        elif not os.environ.get("DATA_GO_KR_KEY", "").strip():
            st.error("코랩에서 인증키 불러오기 셀을 실행해 주세요.")
        else:
            try:
                with st.spinner(f"{district}의 {page} 점포를 찾는 중…"):
                    stores = fetch_matching_stores(district_code, page)
            except (requests.RequestException, ValueError) as e:
    response = getattr(e, "response", None)
    status = (
        response.status_code
        if response is not None
        else "없음"
    )
    st.error(
        f"API 조회 실패 · 오류 종류: {type(e).__name__}"
        f" · HTTP 상태: {status}"
    )
            else:
                if stores:
                    columns = {
                        "signguNm": "자치구",
                        "bizesNm": "상호명",
                        "indsSclsNm": "세부 업종",
                        "rdnmAdr": "도로명주소",
                    }
                    table = pd.DataFrame(stores).reindex(columns=list(columns))
                    st.caption(f"{district} · {page} · {len(stores)}건")
                    st.dataframe(table.rename(columns=columns), hide_index=True)
                else:
                    st.info(f"{district}에서 조건에 맞는 {page} 점포를 찾지 못했어요.")
