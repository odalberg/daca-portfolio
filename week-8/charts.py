"""
charts.py
---------
Plotly graafikud, mida kasutavad nii nädalaraport (report.py) kui ka
Streamlit dashboard (dashboard.py). Ühine kood = sama välimus mõlemas.
"""

from datetime import timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

LOCATIONS = ["Tallinn", "Tartu", "Pärnu", "Online"]
WEEKDAYS_ET = ["E", "T", "K", "N", "R", "L", "P"]

# Colour palette — inspired by clean modern dashboards (teal, coral, amber, lavender)
CHART_COLORS = ["#2CC5B7", "#E8585A", "#FFBE0B", "#9B8FEA"]


def location_color(location):
    """Asukoha püsiv värv (sama asukoht = sama värv igal graafikul)."""
    i = LOCATIONS.index(location) if location in LOCATIONS else len(LOCATIONS)
    return CHART_COLORS[i % len(CHART_COLORS)]


def _day_axis(days):
    """X-telg: kuni 2 nädalat -> 'E 25.12' iga päeva kohta, pikem periood -> kuupäevad."""
    if len(days) <= 14:
        return dict(
            showgrid=False,
            tickmode="array",
            tickvals=list(days),
            ticktext=[f"{WEEKDAYS_ET[d.weekday()]} {d:%d.%m}" for d in days],
        )
    return dict(showgrid=False, tickformat="%d.%m.%y")


def chart_daily_by_location(df, start, end=None, locations=None):
    """Päevane käive asukohtade lõikes, puuduvad päevad = 0.

    start, end: perioodi esimene ja viimane päev (end puudub -> start + 6 päeva, st üks nädal).
    locations:  näidatavad asukohad (vaikimisi kõik LOCATIONS).
    """
    end = end or start + timedelta(days=6)
    locations = locations or LOCATIONS
    days = pd.date_range(start, end, freq="D")
    daily = (
        df.assign(day=df["sale_date"].dt.normalize())
        .groupby(["day", "store_location"])["total_price"]
        .sum()
        .reindex(
            pd.MultiIndex.from_product(
                [days, locations], names=["day", "store_location"]
            ),
            fill_value=0,
        )
        .reset_index(name="käive")
    )

    fig = px.line(
        daily,
        x="day",
        y="käive",
        color="store_location",
        category_orders={"store_location": locations},
        color_discrete_map={loc: location_color(loc) for loc in locations},
        # Alati SVG: pika perioodi (>1000 punkti) korral valiks Plotly muidu WebGL-i
        # (scattergl), mis ei toeta line_shape="spline" -> ValueError
        render_mode="svg",
        title="Päevane käive asukohtade lõikes",
        labels={"day": "Päev", "käive": "Käive (EUR)", "store_location": "Asukoht"},
        template="simple_white",
    )
    fig.update_traces(
        line=dict(width=2.5),
        line_shape="spline",
        mode="lines",
        hovertemplate="%{y:,.2f} €",
    )
    fig.update_layout(
        hovermode="x unified",
        yaxis_tickformat=",.0f",
        showlegend=False,
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        xaxis=_day_axis(days),
        yaxis=dict(gridcolor="#f0f1f3", gridwidth=1),
        margin=dict(r=70),
    )
    # End-of-line labels instead of a separate legend box.
    # Sildid lükatakse üksteisest lahku (min vahe ~7% y-telje ulatusest),
    # et lähedased jooned (nt Tallinn ja Online) ei kirjutaks silte üksteise peale.
    labels = [
        (trace.name, pd.Timestamp(trace.x[-1]), float(trace.y[-1]))
        for trace in fig.data
        if len(trace.x) > 0 and len(trace.y) > 0
    ]
    y_max = max((float(max(t.y)) for t in fig.data if len(t.y)), default=0)
    y_min = min((float(min(t.y)) for t in fig.data if len(t.y)), default=0)
    gap = max(y_max - min(y_min, 0), 1) * 0.07
    placed = []
    for name, x_last, y_last in sorted(labels, key=lambda item: item[2]):
        y_label = y_last if not placed else max(y_last, placed[-1] + gap)
        placed.append(y_label)
        fig.add_annotation(
            # Timestamp, mitte numpy datetime64: viimane annab JSON-is nanosekundid
            # ja silt satub graafiku vasakusse serva
            x=x_last,
            y=y_label,
            text=name,
            showarrow=False,
            xanchor="left",
            xshift=8,
            font=dict(color=location_color(name), size=11),
        )
    return fig


def chart_location_totals(summary, title="Nädala käive asukohtade kaupa"):
    """Käive asukohtade kaupa (sõõrikdiagramm, värvid samad mis joongraafikul)."""
    data = summary.reindex([l for l in LOCATIONS if l in summary.index])
    colors = [location_color(l) for l in data.index]
    total = data["käive"].sum()
    fig = go.Figure(
        go.Pie(
            labels=data.index,
            values=data["käive"],
            hole=0.62,
            sort=False,
            marker=dict(colors=colors, line=dict(color="#ffffff", width=2)),
            textinfo="percent",
            textfont=dict(size=12, color="#ffffff"),
            hovertemplate="%{label}: %{value:,.0f} € (%{percent})<extra></extra>",
        )
    )
    fig.update_layout(
        title=title,
        template="simple_white",
        paper_bgcolor="#ffffff",
        separators=", ",
        legend=dict(orientation="v", x=1.0, y=0.5, font=dict(size=12)),
        annotations=[
            dict(
                text=f"<b>{total:,.0f} €</b><br><span style='font-size:11px;color:#6b7280'>kokku</span>".replace(
                    ",", " "
                ),
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=18, color="#1d2433"),
            )
        ],
        margin=dict(t=60, b=20, l=20, r=20),
    )
    return fig


def create_weekly_chart(df_weekly, highlight_week=None, df_prev=None):
    """Joondiagramm nädalasest käibest (calculate_weekly_aggregates väljund).

    df_weekly veerud: week (nädala lõpp, P), revenue, orders, avg_order_value.
    highlight_week: nädala pühapäev (date) – raporti nädal (suurem punkt).
    df_prev: valikuline, sama periood eelmisel aastal (nädalad -52 nädalat).
             Joonistatakse sel aastal vastava nädala kohale (week + 364 päeva).
    Stiil: sujuvad jooned + punktid + poolläbipaistev täide, legend üleval paremal.
    """
    if df_weekly is None or df_weekly.empty:
        raise ValueError("create_weekly_chart: nädalaandmed on tühjad")

    NAVY, SKY = "#2D3E9E", "#4FC3E8"
    cur = df_weekly.reset_index(drop=True)
    n = len(cur)
    fig = go.Figure()

    # Eelmine aasta – nihutatakse 52 nädalat edasi, et kattuks sama nädalaga
    ymax = float(cur["revenue"].max())
    if df_prev is not None and not df_prev.empty:
        prev = df_prev.copy()
        prev["x"] = prev["week"] + pd.Timedelta(weeks=52)
        prev = prev[prev["x"].isin(cur["week"])].reset_index(drop=True)
    if df_prev is not None and not df_prev.empty and not prev.empty:
        x_prev = prev["x"]
        ymax = max(ymax, float(prev["revenue"].max()))
        fig.add_trace(
            go.Scatter(
                x=x_prev,
                y=prev["revenue"],
                name="Eelmine aasta",
                mode="lines+markers",
                line=dict(color=SKY, width=2, shape="spline", smoothing=1.0),
                marker=dict(size=6, color=SKY),
                fill="tozeroy",
                fillgradient=dict(
                    type="vertical",
                    colorscale=[
                        [0, "rgba(79,195,232,0.0)"],
                        [1, "rgba(79,195,232,0.35)"],
                    ],
                ),
                customdata=prev["week"].dt.strftime("%d.%m.%y"),
                hovertemplate="Nädal %{customdata}<br>Käive %{y:,.0f} EUR<extra>Eelmine aasta</extra>",
            )
        )

    sizes = [7] * n
    if highlight_week is not None:
        idx = cur.index[cur["week"].dt.date == highlight_week].tolist()
        for i in idx:
            sizes[i] = 12
    fig.add_trace(
        go.Scatter(
            x=cur["week"],
            y=cur["revenue"],
            name="See aasta",
            mode="lines+markers",
            line=dict(color=NAVY, width=2.5, shape="spline", smoothing=1.0),
            marker=dict(size=sizes, color=NAVY),
            cliponaxis=False,
            fill="tozeroy",
            fillgradient=dict(
                type="vertical",
                colorscale=[[0, "rgba(45,62,158,0.0)"], [1, "rgba(45,62,158,0.18)"]],
            ),
            customdata=cur[["orders", "avg_order_value"]].values,
            hovertemplate=(
                "Nädal %{x|%d.%m.%y}<br>Käive %{y:,.0f} EUR<br>"
                "Tellimusi %{customdata[0]}<br>Keskmine %{customdata[1]:,.2f} EUR<extra></extra>"
            ),
        )
    )

    fig.update_layout(
        title=dict(
            text=(
                "<b>Nädalane käive</b><br><span style='font-size:13px;color:#8a909c'>"
                "Viimased %d nädalat vs sama periood eelmisel aastal</span>" % n
            ),
            x=0.02,
            y=0.95,
            font=dict(size=17, color="#1d2433"),
        ),
        legend=dict(
            orientation="h",
            x=1,
            xanchor="right",
            y=1.12,
            yanchor="bottom",
            font=dict(size=12, color="#6b7280"),
            itemsizing="constant",
            traceorder="reversed",
        ),
        separators=", ",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        margin=dict(l=50, r=20, t=90, b=40),
        hovermode="x unified",
        xaxis=dict(
            showgrid=False,
            showline=False,
            tickformat="%d.%m",
            ticks="",
            tickfont=dict(color="#8a909c", size=11),
            title=None,
        ),
        yaxis=dict(
            gridcolor="#f0f1f3",
            zeroline=False,
            showline=False,
            ticks="",
            tickformat=",.0f",
            labelalias={"0": ""},  # alumist nulli ei näidata (paistis x-teljel)
            tickfont=dict(color="#8a909c", size=11),
            title=None,
            rangemode="tozero",
            range=[0, ymax * 1.1],
            autorange=False,
        ),
    )
    return fig
