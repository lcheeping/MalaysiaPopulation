"""Interactive Malaysia Population Dashboard, Streamlit Lab Exercise 2.

The data is offline-ready. The state boundary map prefers an official DOSM GeoJSON
source when accessible. When offline, a Malaysia silhouette with labelled state
markers is used instead. All charts use the same 2024/2025 population dataset.
"""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

from analytics import growth_categories, load_population, match_boundaries, selected_year

st.set_page_config(page_title="Malaysia Population Dashboard | Lab 2", page_icon="🇲🇾",
                   layout="wide", initial_sidebar_state="expanded")
GREEN = "#0A8276"
MID = "#68B8AC"
MINT = "#B8DEDA"
DARK = "#203936"
PALE = "#EDF7F5"
DATA_DIR = Path(__file__).resolve().parent / "data"
# State label points are indicative map positions, not official administrative centroids.
COORDS = {
    "Johor": (1.92,103.39), "Kedah": (6.02,100.59), "Kelantan": (5.45,102.17),
    "Melaka": (2.22,102.26), "Negeri Sembilan": (2.76,102.19),
    "Pahang": (3.88,102.56), "Perak": (4.66,101.13), "Perlis": (6.51,100.19),
    "Pulau Pinang": (5.42,100.34), "Sabah": (5.40,116.64),
    "Sarawak": (2.75,113.39), "Selangor": (3.33,101.48),
    "Terengganu": (5.09,103.02), "W.P. Kuala Lumpur": (3.15,101.69),
    "W.P. Labuan": (5.29,115.25), "W.P. Putrajaya": (2.92,101.69),
}

st.markdown("""
<style>
 .stApp, [data-testid="stAppViewContainer"] {background:#FFFFFF; color:#203936;}
 .block-container {padding-top:1.6rem;padding-bottom:2rem;max-width:1650px;}
 [data-testid="stSidebar"] {background:#EDF7F5;}
 [data-testid="stMetric"] {background:#F4F9F8;border:1px solid #CCE8E3;
     border-radius:10px;padding:12px 15px;}
 [data-testid="stMetricLabel"] {color:#386C65;}
 h1,h2,h3 {color:#203936;}
 .eyebrow {color:#0A8276;text-transform:uppercase;letter-spacing:.09em;font-weight:700;font-size:.76rem;}
 .subtitle {color:#617774;font-size:0.98rem;margin-bottom:12px;}
 .surface {background:#F6FAF9;border:1px solid #D5EBE7;border-radius:12px;padding:12px 17px;margin-bottom:12px;}
 .tiny {font-size:.78rem;color:#647875;}
 </style>
""", unsafe_allow_html=True)

@st.cache_data
def data():
    return load_population()

@st.cache_data(ttl=86400, show_spinner=False)
def fetch_boundaries():
    """Fetch boundaries from DOSM. Unavailable network falls back to offline map."""
    url = "https://raw.githubusercontent.com/dosm-malaysia/data-open/main/datasets/geodata/administrative_1_state.geojson"
    try:
        response = requests.get(url, timeout=8)
        response.raise_for_status()
        document = response.json()
        if document.get("type") == "FeatureCollection":
            return document
    except (requests.RequestException, ValueError):
        pass
    return None


def malaysia_map(current):
    geo = fetch_boundaries()
    if geo is not None:
        matched = match_boundaries(geo.get("features", []), current)
        # Demand complete coverage to avoid silently omitting small Federal Territories.
        if len(matched["features"]) >= len(current):
            fig = px.choropleth(current, geojson=matched, locations="state",
                                color="population_million", featureidkey="id",
                                hover_name="state",
                                hover_data={"state":False,"population_million":":.1f","growth_pct":":.1f"},
                                color_continuous_scale=["#E8F5F2", "#89CCC1", GREEN, "#075D54"],
                                labels={"population_million":"Population (M)","growth_pct":"Annual growth (%)"})
            fig.update_geos(fitbounds="geojson", visible=False, bgcolor="white", projection_type="mercator")
            fig.update_layout(height=340, margin=dict(l=0,r=0,t=0,b=0),paper_bgcolor="white")
            return fig, True

    # Guaranteed offline fallback uses the real country shoreline and state value markers.
    outline = json.loads((DATA_DIR / "malaysia_outline.geojson").read_text())
    fig = go.Figure()
    for polygon in outline["features"][0]["geometry"]["coordinates"]:
        for ring in polygon:
            fig.add_trace(go.Scattergeo(lon=[p[0] for p in ring],lat=[p[1] for p in ring],
                        mode="lines",fill="toself",fillcolor="#E5F4F1",
                        line=dict(color="#75B6AB",width=1.5),hoverinfo="skip",showlegend=False))
    dots = current.assign(lat=current.state.map(lambda x: COORDS[x][0]),
                          lon=current.state.map(lambda x: COORDS[x][1]))
    fig.add_trace(go.Scattergeo(
        lat=dots.lat,lon=dots.lon,mode="markers",
        text=dots.state,customdata=dots[["population_million","growth_pct"]].to_numpy(),
        marker=dict(size=(dots.population_million * 4 + 9).tolist(),
                    color=dots.population_million,coloraxis="coloraxis",opacity=.89,
                    line=dict(width=1,color="white")),
        hovertemplate="<b>%{text}</b><br>Population: %{customdata[0]:.1f} million"
                      "<br>Annual growth: %{customdata[1]:.1f}%<extra></extra>",showlegend=False))
    fig.update_layout(coloraxis=dict(colorscale=[[0,"#B8DEDA"],[.5,GREEN],[1,"#04564F"]],
                                    colorbar=dict(title="Million",thickness=10,len=.7)),
        geo=dict(scope="asia",projection_type="mercator",showcoastlines=False,
                 showcountries=False,showland=False,showocean=False,bgcolor="white",
                 lonaxis=dict(range=[99,119.8]),lataxis=dict(range=[.5,7.3])),
        height=340,margin=dict(l=0,r=0,t=0,b=0),paper_bgcolor="white")
    return fig, False

population = data()
with st.sidebar:
    st.markdown("## 🇲🇾 Malaysia Population Dashboard")
    st.caption("Lab Exercise 2 | Department of Statistics Malaysia")
    year = st.selectbox("Select a year", sorted(population.year.unique(),reverse=True))
    names = sorted(population.state.unique())
    chosen_states = st.multiselect("Filter states / Federal Territories", names,
                                   placeholder="All 16 states and territories")
    threshold = st.slider("Growth threshold (%)",min_value=0.0,max_value=3.0,
                          value=.5,step=.1)
    st.markdown("---")
    st.caption("Light mode | Green theme")
    st.info("Population values in this exercise are rounded to **0.1 million** in the DOSM report. Growth rates are the published percentages.")
    with st.expander("About the data", expanded=False):
        st.markdown("2024 and 2025 estimates. Source: [DOSM population estimates, 2025](https://www.dosm.gov.my/uploads/release-content/file_20250821151339.pdf). All map and charts use the same regional values.")

current = selected_year(population, year, chosen_states or None)
previous = selected_year(population, 2024, chosen_states or None)
st.markdown('<div class="eyebrow">Malaysia | Data dashboard</div>', unsafe_allow_html=True)
st.title("Malaysia Population Dashboard")
st.markdown('<div class="subtitle">Explore populations across 13 states and 3 Federal Territories - white dashboard inspired by the Streamlit population tutorial.</div>',unsafe_allow_html=True)

if current.empty:
    st.warning("No states selected. Clear the state filter to view the dashboard.")
    st.stop()

m1,m2,m3,m4 = st.columns(4)
# DOSM publishes a separate national total (34.1 M in 2024, 34.2 M in 2025).
# Component state values were rounded independently to 0.1 M, so their sum
# is not necessarily the official national figure.
all_places = len(current) == population.state.nunique()
reported_national = {2024:34.1, 2025:34.2}
shown_population = reported_national[int(year)] if all_places else current.population_million.sum()
m1.metric("Malaysia total (DOSM)" if all_places else "Selected population (rounded)",
          f"{shown_population:.1f} M")
m2.metric("States / territories",str(len(current)))
m3.metric("Highest growth rate",f"{current.growth_pct.max():.1f}%")
m4.metric("Above growth threshold",f"{int((current.growth_pct>threshold).sum())} / {len(current)}")

left, center, right = st.columns([1.05, 3.25, 1.5],gap="medium")
with left:
    st.subheader("Population insights")
    greatest = current.sort_values("growth_pct",ascending=False).iloc[0]
    lowest = current.sort_values("growth_pct").iloc[0]
    st.metric("Highest annual growth",greatest.state, f"{greatest.growth_pct:.1f}%")
    st.metric("Lowest annual growth",lowest.state, f"{lowest.growth_pct:.1f}%", delta_color="off")
    st.caption("Growth values are DOSM annual percentages.")
with center:
    st.subheader("Population by state")
    fig, exact = malaysia_map(current)
    st.plotly_chart(fig,width="stretch")
    if not exact:
        st.caption("Malaysia country outline with approximate state marker positions. State boundary polygons require online access to official DOSM map data.")
    else:
        st.caption("Official Malaysian state and Federal Territory boundary map.")
with right:
    st.subheader("Top states")
    top = current.nlargest(min(10,len(current)),"population_million")
    bars = alt.Chart(top).mark_bar(cornerRadiusEnd=3,color=GREEN).encode(
        y=alt.Y("state:N",sort="-x",axis=alt.Axis(title=None,labelLimit=160)),
        x=alt.X("population_million:Q",axis=alt.Axis(title="Millions")),
        tooltip=["state:N",alt.Tooltip("population_million:Q",format=".1f",title="Population (M)"),
                 alt.Tooltip("growth_pct:Q",format=".1f",title="Growth (%)")]
    ).properties(height=340)
    st.altair_chart(bars,width="stretch")

bottom_left,bottom_right = st.columns([1.05,4.85],gap="medium")
with bottom_left:
    st.subheader("State growth")
    cats = growth_categories(current,threshold)
    donut = go.Figure(data=[go.Pie(labels=cats.category,values=cats["count"],hole=.72,
                        marker=dict(colors=[GREEN,MINT]),sort=False,
                        textinfo="none",hovertemplate="%{label}: %{value} places<extra></extra>")])
    percent = 100*cats["count"].iloc[0]/len(current)
    donut.update_layout(paper_bgcolor="white",height=265,showlegend=False,
                        annotations=[dict(text=f"{percent:.0f}%",x=.5,y=.5,font=dict(size=31,color=GREEN),showarrow=False)],
                        margin=dict(l=5,r=5,b=5,t=0))
    st.plotly_chart(donut,width="stretch")
    st.caption(f"{int(cats['count'].iloc[0])} of {len(current)} places above {threshold:g}% annual growth")
with bottom_right:
    st.subheader("States population heatmap")
    heat_data = population[population.state.isin(current.state)].copy()
    sorter = current.sort_values("population_million",ascending=False).state.tolist()
    heat = alt.Chart(heat_data).mark_rect(stroke="white",strokeWidth=2).encode(
        x=alt.X("state:N",title="State / Federal Territory",sort=sorter,axis=alt.Axis(labelAngle=-58,labelLimit=140)),
        y=alt.Y("year:O",title="Year"),
        color=alt.Color("population_million:Q", title="Millions",scale=alt.Scale(range=["#EAF7F4",GREEN,"#04534C"])),
        tooltip=["state:N","year:O",alt.Tooltip("population_million:Q",title="Population (M)",format=".1f"),
                 alt.Tooltip("growth_pct:Q",title="Growth (%)",format=".1f")]
    ).properties(height=265)
    st.altair_chart(heat,width="stretch")

st.divider()
st.subheader("Population data")
table = current.rename(columns={"state":"State / Territory","year":"Year","population_million":"Population (million)","growth_pct":"Annual growth (%)"})
st.dataframe(table,hide_index=True,width="stretch",
             column_config={"Population (million)":st.column_config.NumberColumn(format="%.1f"),
                            "Annual growth (%)":st.column_config.NumberColumn(format="%.1f")})
st.download_button("Download filtered data as CSV", data=table.to_csv(index=False).encode(),
                   file_name=f"malaysia_population_{year}.csv",mime="text/csv")
st.caption("Source: [Department of Statistics Malaysia, Current Population Estimates, 2025](https://www.dosm.gov.my/uploads/release-content/file_20250821151339.pdf), Table 1. "
           "State totals are reported to the nearest 0.1 million, so small differences in totals are a rounding effect. "
           "Unlike the US tutorial, this dataset contains growth rates, not state migration counts. "
           "Reference: [Building a dashboard in Python using Streamlit](https://discuss.streamlit.io/t/building-a-dashboard-in-python-using-streamlit/60621).")
