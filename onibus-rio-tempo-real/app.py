from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html import escape
from typing import Any
from zoneinfo import ZoneInfo

import folium
import pandas as pd
import requests
import streamlit as st
from folium.plugins import MarkerCluster
from streamlit_autorefresh import st_autorefresh
from streamlit_folium import st_folium


RIO_TZ = ZoneInfo("America/Sao_Paulo")
SPPO_URL = "https://dados.mobilidade.rio/gps/sppo"
BRT_URL = "https://dados.mobilidade.rio/gps/brt"
REQUEST_TIMEOUT_SECONDS = 35
SPPO_WINDOW_SECONDS = 45
CACHE_TTL_SECONDS = 20
AUTO_REFRESH_MS = 30_000
MAX_STALE_MINUTES = 20
RIO_CENTER = [-22.9068, -43.1729]
RIO_BOUNDS = {
    "min_lat": -23.15,
    "max_lat": -22.55,
    "min_lon": -43.85,
    "max_lon": -42.85,
}
HTTP_HEADERS = {
    "User-Agent": "onibus-rio-tempo-real/1.0",
    "Accept": "application/json",
}


class DataSourceError(Exception):
    """Erro amigavel para falhas nas fontes de dados."""


class DataSourceTimeout(DataSourceError):
    """Erro amigavel para timeout nas fontes de dados."""


@dataclass(frozen=True)
class VehicleLocation:
    modal: str
    linha: str
    veiculo: str
    latitude: float
    longitude: float
    velocidade: float | None
    datahora: datetime | None
    trajeto: str = ""
    sentido: str = ""


def normalize_line(value: Any) -> str:
    return str(value or "").strip().upper().replace(" ", "")


def line_matches(source_line: Any, query: str) -> bool:
    line = normalize_line(source_line)
    wanted = normalize_line(query)
    if not line or not wanted:
        return False
    if line == wanted:
        return True
    if wanted.isdigit():
        return any(
            line.startswith(prefix) and line[len(prefix) :] == wanted
            for prefix in ("SP", "SV", "SN", "SE")
        )
    return False


def parse_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip().replace(",", ".")
    if value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_unix_ms(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    try:
        milliseconds = int(float(str(value).strip().replace(",", ".")))
    except (TypeError, ValueError):
        return None
    return datetime.fromtimestamp(milliseconds / 1000, tz=timezone.utc).astimezone(
        RIO_TZ
    )


def is_valid_coordinate(latitude: float | None, longitude: float | None) -> bool:
    if latitude is None or longitude is None:
        return False
    return (
        RIO_BOUNDS["min_lat"] <= latitude <= RIO_BOUNDS["max_lat"]
        and RIO_BOUNDS["min_lon"] <= longitude <= RIO_BOUNDS["max_lon"]
    )


def is_recent(timestamp: datetime | None) -> bool:
    if timestamp is None:
        return False
    age = datetime.now(RIO_TZ) - timestamp
    return timedelta(seconds=-60) <= age <= timedelta(minutes=MAX_STALE_MINUTES)


def fetch_json(url: str, params: dict[str, str] | None = None) -> Any:
    try:
        response = requests.get(
            url,
            params=params,
            headers=HTTP_HEADERS,
            timeout=(8, REQUEST_TIMEOUT_SECONDS),
        )
        response.raise_for_status()
        return response.json()
    except requests.Timeout as exc:
        raise DataSourceTimeout("A API demorou para responder, tente novamente.") from exc
    except requests.RequestException as exc:
        raise DataSourceError("A API não respondeu como esperado agora.") from exc
    except ValueError as exc:
        raise DataSourceError("A API retornou dados em formato inesperado.") from exc


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def fetch_sppo_records() -> list[dict[str, Any]]:
    now = datetime.now(RIO_TZ)
    start = now - timedelta(seconds=SPPO_WINDOW_SECONDS)
    params = {
        "dataInicial": start.strftime("%Y-%m-%d %H:%M:%S"),
        "dataFinal": now.strftime("%Y-%m-%d %H:%M:%S"),
    }
    data = fetch_json(SPPO_URL, params=params)
    if not isinstance(data, list):
        raise DataSourceError("A API de ônibus comum retornou dados inesperados.")
    return data


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def fetch_brt_records() -> list[dict[str, Any]]:
    data = fetch_json(BRT_URL)
    if not isinstance(data, dict) or not isinstance(data.get("veiculos"), list):
        raise DataSourceError("A API do BRT retornou dados inesperados.")
    return data["veiculos"]


def normalize_sppo(record: dict[str, Any]) -> VehicleLocation | None:
    latitude = parse_float(record.get("latitude"))
    longitude = parse_float(record.get("longitude"))
    if not is_valid_coordinate(latitude, longitude):
        return None
    timestamp = parse_unix_ms(record.get("datahora"))
    return VehicleLocation(
        modal="Ônibus comum",
        linha=normalize_line(record.get("linha")),
        veiculo=str(record.get("ordem") or "Sem identificação"),
        latitude=latitude,
        longitude=longitude,
        velocidade=parse_float(record.get("velocidade")),
        datahora=timestamp,
    )


def normalize_brt(record: dict[str, Any]) -> VehicleLocation | None:
    latitude = parse_float(record.get("latitude"))
    longitude = parse_float(record.get("longitude"))
    if not is_valid_coordinate(latitude, longitude):
        return None
    timestamp = parse_unix_ms(record.get("dataHora"))
    line = normalize_line(record.get("linha"))
    if line == "0":
        return None
    return VehicleLocation(
        modal="BRT",
        linha=line,
        veiculo=str(record.get("codigo") or record.get("placa") or "Sem identificação"),
        latitude=latitude,
        longitude=longitude,
        velocidade=parse_float(record.get("velocidade")),
        datahora=timestamp,
        trajeto=str(record.get("trajeto") or ""),
        sentido=str(record.get("sentido") or ""),
    )


def get_locations(line: str, modal_filter: str) -> tuple[list[VehicleLocation], list[str]]:
    locations: list[VehicleLocation] = []
    warnings: list[str] = []

    if modal_filter in ("Todos", "Ônibus comum"):
        try:
            for record in fetch_sppo_records():
                if line_matches(record.get("linha"), line):
                    location = normalize_sppo(record)
                    if location and is_recent(location.datahora):
                        locations.append(location)
        except DataSourceError as exc:
            warnings.append(f"Ônibus comum: {exc}")

    if modal_filter in ("Todos", "BRT"):
        try:
            for record in fetch_brt_records():
                if line_matches(record.get("linha"), line):
                    location = normalize_brt(record)
                    if location and is_recent(location.datahora):
                        locations.append(location)
        except DataSourceError as exc:
            warnings.append(f"BRT: {exc}")

    locations.sort(
        key=lambda item: item.datahora or datetime.min.replace(tzinfo=RIO_TZ),
        reverse=True,
    )
    return locations, warnings


def format_datetime(value: datetime | None) -> str:
    if value is None:
        return "Sem horário"
    return value.strftime("%d/%m/%Y %H:%M:%S")


def format_speed(value: float | None) -> str:
    if value is None:
        return "Sem dado"
    return f"{value:.0f} km/h"


def build_popup(location: VehicleLocation) -> str:
    details = [
        ("Modal", location.modal),
        ("Linha", location.linha),
        ("Veículo", location.veiculo),
        ("Velocidade", format_speed(location.velocidade)),
        ("Atualizado", format_datetime(location.datahora)),
    ]
    if location.sentido:
        details.append(("Sentido", location.sentido.title()))
    if location.trajeto:
        details.append(("Trajeto", location.trajeto))

    rows = "".join(
        f"<div><strong>{escape(label)}:</strong> {escape(str(value))}</div>"
        for label, value in details
    )
    return f"""
    <div style="font-family: Arial, sans-serif; font-size: 14px; line-height: 1.45;">
        <div style="font-weight: 800; color: #0f3557; margin-bottom: 6px;">
            {escape(location.modal)} - Linha {escape(location.linha)}
        </div>
        {rows}
    </div>
    """


def build_map(locations: list[VehicleLocation]) -> folium.Map:
    if locations:
        center = [
            sum(item.latitude for item in locations) / len(locations),
            sum(item.longitude for item in locations) / len(locations),
        ]
        zoom = 12
    else:
        center = RIO_CENTER
        zoom = 11

    map_object = folium.Map(
        location=center,
        zoom_start=zoom,
        tiles=None,
        control_scale=True,
        prefer_canvas=True,
    )
    folium.TileLayer(
        tiles="CartoDB positron",
        name="Mapa claro",
        attr="CartoDB",
    ).add_to(map_object)

    cluster = MarkerCluster(name="Veículos encontrados").add_to(map_object)
    for location in locations:
        color = "blue" if location.modal == "Ônibus comum" else "green"
        icon = folium.Icon(color=color, icon="bus", prefix="fa")
        folium.Marker(
            location=[location.latitude, location.longitude],
            tooltip=f"{location.modal} {location.linha} - {location.veiculo}",
            popup=folium.Popup(build_popup(location), max_width=330),
            icon=icon,
        ).add_to(cluster)

    if locations:
        map_object.fit_bounds(
            [[item.latitude, item.longitude] for item in locations],
            padding=(24, 24),
        )

    return map_object


def make_table(locations: list[VehicleLocation]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Modal": item.modal,
                "Linha": item.linha,
                "Veículo": item.veiculo,
                "Velocidade": format_speed(item.velocidade),
                "Sentido": item.sentido.title() if item.sentido else "-",
                "Trajeto": item.trajeto or "-",
                "Atualizado": format_datetime(item.datahora),
            }
            for item in locations
        ]
    )


def render_css() -> None:
    st.markdown(
        """
        <style>
        :root {
            --rio-blue: #0f6fb5;
            --rio-green: #129575;
            --rio-coral: #f06449;
            --rio-yellow: #f6c85f;
            --ink: #123047;
            --muted: #5d6f7f;
            --surface: #ffffff;
            --soft: #eef6fb;
        }

        .stApp {
            background:
                linear-gradient(180deg, #f7fbff 0%, #eef6fb 46%, #fff8ea 100%);
            color: var(--ink);
        }

        .block-container {
            padding-top: 3rem;
            padding-bottom: 2rem;
            max-width: 1180px;
        }

        #MainMenu,
        footer,
        header,
        [data-testid="stToolbar"] {
            visibility: hidden;
            height: 0;
        }

        h1, h2, h3 {
            letter-spacing: 0;
            color: var(--ink);
        }

        .app-header {
            background: linear-gradient(135deg, #ffffff 0%, #edf8ff 100%);
            border: 1px solid #d5e8f4;
            border-left: 8px solid var(--rio-coral);
            border-radius: 8px;
            padding: 1rem 1.1rem;
            margin-bottom: 1rem;
            box-shadow: 0 8px 24px rgba(30, 70, 100, 0.08);
        }

        .app-title {
            margin: 0;
            font-size: 2.1rem;
            line-height: 1.12;
            font-weight: 850;
        }

        .app-subtitle {
            margin: 0.35rem 0 0;
            color: var(--muted);
            font-size: 1.02rem;
        }

        .status-pill {
            display: inline-flex;
            align-items: center;
            border-radius: 999px;
            padding: 0.35rem 0.65rem;
            background: #fff2cf;
            color: #62480a;
            border: 1px solid #f1d98f;
            font-weight: 700;
            font-size: 0.88rem;
            margin-top: 0.7rem;
        }

        div[data-testid="stForm"] {
            background: var(--surface);
            border: 1px solid #dce9f0;
            border-radius: 8px;
            padding: 1rem;
            box-shadow: 0 8px 20px rgba(30, 70, 100, 0.07);
        }

        div[data-testid="stTextInput"] label,
        div[data-testid="stRadio"] label {
            font-weight: 800;
            color: var(--ink);
        }

        div[data-testid="stTextInput"] input {
            border-radius: 8px;
            border: 2px solid #c9dce8;
            min-height: 3rem;
            font-size: 1.15rem;
            font-weight: 750;
        }

        div[data-testid="stTextInput"] input:focus {
            border-color: var(--rio-green);
            box-shadow: 0 0 0 0.16rem rgba(18, 149, 117, 0.16);
        }

        div[data-testid="stFormSubmitButton"] button {
            background: var(--rio-coral) !important;
            color: white !important;
            border: 0 !important;
            border-radius: 8px;
            min-height: 3rem;
            font-weight: 850;
            font-size: 1rem;
        }

        div[data-testid="stFormSubmitButton"] button *,
        div[data-testid="stFormSubmitButton"] button:focus *,
        div[data-testid="stFormSubmitButton"] button:active * {
            color: inherit !important;
            opacity: 1 !important;
        }

        div[data-testid="stFormSubmitButton"] button:hover {
            background: #d94f35 !important;
            color: white !important;
            border: 0 !important;
        }

        div[data-testid="stFormSubmitButton"] button:disabled {
            background: #f8fafc !important;
            color: #657789 !important;
            border: 2px solid #f2a093 !important;
            opacity: 1 !important;
        }

        div[data-testid="stFormSubmitButton"] button:disabled * {
            color: #657789;
            opacity: 1;
        }

        div[data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #dce9f0;
            border-radius: 8px;
            padding: 0.8rem 0.85rem;
            box-shadow: 0 7px 18px rgba(30, 70, 100, 0.06);
        }

        div[data-testid="stMetricLabel"] {
            color: var(--muted);
            font-weight: 800;
        }

        div[data-testid="stMetricValue"] {
            color: var(--ink);
        }

        .map-shell {
            border: 1px solid #dce9f0;
            border-radius: 8px;
            overflow: hidden;
            background: white;
            box-shadow: 0 9px 24px rgba(30, 70, 100, 0.08);
        }

        .legend {
            display: flex;
            gap: 0.75rem;
            flex-wrap: wrap;
            margin: 0.6rem 0 0.8rem;
            color: var(--muted);
            font-weight: 700;
        }

        .legend span {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
        }

        .dot {
            width: 0.75rem;
            height: 0.75rem;
            border-radius: 999px;
            display: inline-block;
        }

        .dot-blue { background: var(--rio-blue); }
        .dot-green { background: var(--rio-green); }

        @media (max-width: 700px) {
            .block-container {
                padding-left: 0.8rem;
                padding-right: 0.8rem;
                padding-top: 3.2rem;
            }

            .app-title {
                font-size: 1.65rem;
            }

            .app-subtitle {
                font-size: 0.96rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state() -> None:
    st.session_state.setdefault("line_query", "")
    st.session_state.setdefault("modal_filter", "Todos")
    st.session_state.setdefault("line_input", "")


def main() -> None:
    st.set_page_config(
        page_title="Cadê meu ônibus Rio",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    init_session_state()
    render_css()
    st_autorefresh(interval=AUTO_REFRESH_MS, key="auto_refresh")

    st.markdown(
        """
        <div class="app-header">
            <h1 class="app-title">Cadê meu ônibus Rio</h1>
            <p class="app-subtitle">Digite a linha e veja os veículos no mapa.</p>
            <div class="status-pill">Atualiza a cada 30 segundos</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("search_form"):
        input_col, filter_col, button_col = st.columns([2.3, 1.3, 1])
        with input_col:
            line_input = st.text_input(
                "Digite a linha",
                key="line_input",
                placeholder="Ex: 799, SV669, 51",
            )
        with filter_col:
            modal_filter = st.radio(
                "Tipo",
                ["Todos", "Ônibus comum", "BRT"],
                index=["Todos", "Ônibus comum", "BRT"].index(
                    st.session_state.get("modal_filter", "Todos")
                ),
                horizontal=True,
            )
        with button_col:
            st.write("")
            submitted = st.form_submit_button("Buscar ônibus", use_container_width=True)

    if submitted:
        st.session_state.line_query = normalize_line(line_input)
        st.session_state.modal_filter = modal_filter

    line_query = st.session_state.line_query
    selected_modal = st.session_state.modal_filter

    if not line_query:
        st.info("Digite uma linha para começar.")
        st.markdown('<div class="map-shell">', unsafe_allow_html=True)
        st_folium(build_map([]), height=520, use_container_width=True, returned_objects=[])
        st.markdown("</div>", unsafe_allow_html=True)
        return

    if submitted:
        with st.spinner("Buscando..."):
            locations, warnings = get_locations(line_query, selected_modal)
    else:
        locations, warnings = get_locations(line_query, selected_modal)

    if warnings:
        for warning in warnings:
            st.warning(warning)

    metric_col_1, metric_col_2, metric_col_3 = st.columns(3)
    moving_count = sum(1 for item in locations if (item.velocidade or 0) > 0)
    newest_update = max((item.datahora for item in locations if item.datahora), default=None)
    metric_col_1.metric("Veículos encontrados", len(locations))
    metric_col_2.metric("Em movimento", moving_count)
    metric_col_3.metric("Último sinal", format_datetime(newest_update))

    st.markdown(
        """
        <div class="legend">
            <span><span class="dot dot-blue"></span>Ônibus comum</span>
            <span><span class="dot dot-green"></span>BRT</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not locations:
        if warnings and len(warnings) == (2 if selected_modal == "Todos" else 1):
            st.error("A API demorou para responder, tente novamente.")
        else:
            st.info("Nenhum ônibus encontrado para essa linha agora.")
        st.caption("Dados podem ter atraso; confira o horário mostrado.")

    st.markdown('<div class="map-shell">', unsafe_allow_html=True)
    st_folium(
        build_map(locations),
        height=560,
        use_container_width=True,
        returned_objects=[],
    )
    st.markdown("</div>", unsafe_allow_html=True)

    if locations:
        st.subheader("Lista dos veículos")
        st.dataframe(
            make_table(locations),
            hide_index=True,
            use_container_width=True,
            height=min(420, 96 + 36 * len(locations)),
        )
        st.caption("Dados podem ter atraso; confira o horário mostrado.")


if __name__ == "__main__":
    main()
