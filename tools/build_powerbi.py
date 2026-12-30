"""
build_powerbi.py – generates the Power BI project (PBIP format) as plain text files.

    python tools/build_powerbi.py

Creates powerbi/Energiemarkt.pbip, which you open in Power BI Desktop. The semantic
model (tables, relationships, DAX measures) and the report pages are defined below,
so the whole dashboard is version-controlled and readable on GitHub.
"""
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "powerbi"
NAME = "Energiemarkt"

# =============================================================================
# 1. SEMANTIC MODEL
# =============================================================================
# column spec: (name, model dataType, M type, formatString, hidden, extra dict)
INT, DBL, TXT, DT = "int64", "double", "string", "dateTime"
M_TYPE = {INT: "Int64.Type", DBL: "type number", TXT: "type text", DT: "type datetime"}

SOURCE_TABLES = {
    "fact_market_hourly": [
        ("ts_local", DT, None, "dd.MM.yyyy HH:mm", False, {}),
        ("date_key", INT, None, None, True, {}),
        ("hour_of_day", INT, None, "0", False, {"summarizeBy": "none"}),
        ("price_eur_mwh", DBL, None, "#,##0.00", False, {}),
        ("load_mwh", DBL, None, "#,##0", False, {}),
        ("solar_mwh", DBL, None, "#,##0", False, {}),
        ("wind_onshore_mwh", DBL, None, "#,##0", False, {}),
        ("wind_offshore_mwh", DBL, None, "#,##0", False, {}),
        ("biomass_mwh", DBL, None, "#,##0", False, {}),
        ("hydro_mwh", DBL, None, "#,##0", False, {}),
        ("other_renew_mwh", DBL, None, "#,##0", False, {}),
        ("lignite_mwh", DBL, None, "#,##0", False, {}),
        ("hard_coal_mwh", DBL, None, "#,##0", False, {}),
        ("gas_mwh", DBL, None, "#,##0", False, {}),
        ("nuclear_mwh", DBL, None, "#,##0", False, {}),
        ("other_conv_mwh", DBL, None, "#,##0", False, {}),
        ("pumped_storage_mwh", DBL, None, "#,##0", False, {}),
        ("renewable_mwh", DBL, None, "#,##0", False, {}),
        ("conventional_mwh", DBL, None, "#,##0", False, {}),
        ("residual_load_mwh", DBL, None, "#,##0", False, {}),
        ("is_negative_price", INT, None, "0", False, {}),
    ],
    "fact_generation_hourly": [
        ("date_key", INT, None, None, True, {}),
        ("hour_of_day", INT, None, "0", False, {"summarizeBy": "none"}),
        ("series_id", INT, None, None, True, {}),
        ("generation_mwh", DBL, None, "#,##0", False, {}),
    ],
    "dim_series": [
        ("series_id", INT, None, None, True, {}),
        ("name_de", TXT, None, None, False, {"sortByColumn": "sort_order"}),
        ("name_en", TXT, None, None, False, {}),
        ("series_type", TXT, None, None, False, {}),
        ("category", TXT, None, None, False, {}),
        ("sort_order", INT, None, None, True, {"summarizeBy": "none"}),
        ("group_de", TXT, None, None, False, {"sortByColumn": "group_sort"}),
        ("group_sort", INT, None, None, True, {"summarizeBy": "none"}),
    ],
    "dim_date": [
        ("date_key", INT, None, None, True, {}),
        ("full_date", DT, "type date", "dd.MM.yyyy", False, {"isKey": True}),
        ("year", INT, None, "0", False, {"summarizeBy": "none"}),
        ("quarter", INT, None, "0", False, {"summarizeBy": "none"}),
        ("month", INT, None, "0", False, {"summarizeBy": "none"}),
        ("month_name_de", TXT, None, None, False, {"sortByColumn": "month"}),
        ("year_month_label", TXT, None, None, False, {}),
        ("iso_week", INT, None, "0", False, {"summarizeBy": "none"}),
        ("weekday_num", INT, None, "0", False, {"summarizeBy": "none"}),
        ("weekday_name_de", TXT, None, None, False, {"sortByColumn": "weekday_num"}),
        ("is_weekend", INT, None, "0", False, {"summarizeBy": "none"}),
        ("is_holiday", INT, None, "0", False, {"summarizeBy": "none"}),
        ("holiday_name", TXT, None, None, False, {}),
        ("is_workday", INT, None, "0", False, {"summarizeBy": "none"}),
        ("season_de", TXT, None, None, False, {}),
        ("month_start", DT, "type date", "MMM yy", False, {}),
    ],
    "v_daily_price_spread": [
        ("date_key", INT, None, None, True, {}),
        ("avg_price_eur_mwh", DBL, None, "#,##0.00", False, {}),
        ("avg_cheapest6_eur_mwh", DBL, None, "#,##0.00", False, {}),
        ("avg_expensive6_eur_mwh", DBL, None, "#,##0.00", False, {}),
        ("spread_eur_mwh", DBL, None, "#,##0.00", False, {}),
    ],
    "v_negative_price_hours": [
        ("ts_local", DT, None, "dd.MM.yyyy HH:mm", False, {}),
        ("date_key", INT, None, None, True, {}),
        ("hour_of_day", INT, None, "0", False, {"summarizeBy": "none"}),
        ("price_eur_mwh", DBL, None, "#,##0.00", False, {}),
        ("solar_pct_of_load", DBL, None, "0.0", False, {}),
        ("wind_pct_of_load", DBL, None, "0.0", False, {}),
        ("renewable_pct_of_load", DBL, None, "0.0", False, {}),
        ("main_driver", TXT, None, None, False, {}),
    ],
    "v_dq_latest": [
        ("checked_at", DT, None, "dd.MM.yyyy HH:mm", False, {}),
        ("check_name", TXT, None, None, False, {}),
        ("series_name", TXT, None, None, False, {}),
        ("status", TXT, None, None, False, {}),
        ("detail", TXT, None, None, False, {}),
    ],
}

RELATIONSHIPS = [
    ("fact_market_hourly", "date_key", "dim_date", "date_key"),
    ("fact_generation_hourly", "date_key", "dim_date", "date_key"),
    ("fact_generation_hourly", "series_id", "dim_series", "series_id"),
    ("v_daily_price_spread", "date_key", "dim_date", "date_key"),
    ("v_negative_price_hours", "date_key", "dim_date", "date_key"),
]

F = "'fact_market_hourly'"
# (name, DAX, formatString, display folder)
MEASURES = [
    ("Ø Strompreis (€/MWh)", f"AVERAGE({F}[price_eur_mwh])", "#,##0.00", "Preis"),
    ("Min. Strompreis (€/MWh)", f"MIN({F}[price_eur_mwh])", "#,##0.00", "Preis"),
    ("Max. Strompreis (€/MWh)", f"MAX({F}[price_eur_mwh])", "#,##0.00", "Preis"),
    ("Preisvolatilität (€/MWh)", f"STDEVX.P({F}, {F}[price_eur_mwh])", "#,##0.00", "Preis"),
    ("Ø Strompreis Vorjahr (€/MWh)",
     "CALCULATE([Ø Strompreis (€/MWh)], SAMEPERIODLASTYEAR('dim_date'[full_date]))", "#,##0.00", "Preis"),
    ("Preisänderung ggü. Vorjahr",
     "DIVIDE([Ø Strompreis (€/MWh)] - [Ø Strompreis Vorjahr (€/MWh)], [Ø Strompreis Vorjahr (€/MWh)])",
     "+0.0%;-0.0%;0.0%", "Preis"),
    ("Stunden mit negativem Preis", f"SUM({F}[is_negative_price]) + 0", "#,##0", "Negative Preise"),
    ("Anteil negativer Stunden",
     f"DIVIDE([Stunden mit negativem Preis], COUNTROWS({F}))", "0.0%", "Negative Preise"),
    ("Negative Stunden (Detail)", "COUNTROWS('v_negative_price_hours')", "#,##0", "Negative Preise"),
    ("Stromverbrauch (TWh)", f"DIVIDE(SUM({F}[load_mwh]), 1000000)", "#,##0.0", "Erzeugung & Verbrauch"),
    ("Erneuerbaren-Anteil",
     f"DIVIDE(SUM({F}[renewable_mwh]), SUM({F}[renewable_mwh]) + SUM({F}[conventional_mwh]))",
     "0.0%", "Erzeugung & Verbrauch"),
    ("Solar-Anteil",
     f"DIVIDE(SUM({F}[solar_mwh]), SUM({F}[renewable_mwh]) + SUM({F}[conventional_mwh]))",
     "0.0%", "Erzeugung & Verbrauch"),
    ("Wind-Anteil",
     f"DIVIDE(SUM({F}[wind_onshore_mwh]) + SUM({F}[wind_offshore_mwh]), "
     f"SUM({F}[renewable_mwh]) + SUM({F}[conventional_mwh]))", "0.0%", "Erzeugung & Verbrauch"),
    ("Erzeugung (GWh)", "DIVIDE(SUM('fact_generation_hourly'[generation_mwh]), 1000)", "#,##0",
     "Erzeugung & Verbrauch"),
    ("Ø Solar (MWh/h)", f"AVERAGE({F}[solar_mwh])", "#,##0", "Erzeugung & Verbrauch"),
    ("Ø Wind (MWh/h)", f"AVERAGEX({F}, {F}[wind_onshore_mwh] + {F}[wind_offshore_mwh])", "#,##0",
     "Erzeugung & Verbrauch"),
    ("Ø Verbrauch (MWh/h)", f"AVERAGE({F}[load_mwh])", "#,##0", "Erzeugung & Verbrauch"),
    # --- load shifting scenario -------------------------------------------------
    ("Tagesverbrauch (Auswahl)", "SELECTEDVALUE('Tagesverbrauch'[Tagesverbrauch (MWh)], 100)", "#,##0",
     "Lastverschiebung"),
    ("Verschiebung (Auswahl)", "SELECTEDVALUE('Lastverschiebung'[Lastverschiebung (%)], 0.2)", "0%",
     "Lastverschiebung"),
    ("Ø Tages-Spread (€/MWh)", "AVERAGE('v_daily_price_spread'[spread_eur_mwh])", "#,##0.00",
     "Lastverschiebung"),
    ("Stromkosten ohne Verschiebung (€)",
     "SUMX('v_daily_price_spread', 'v_daily_price_spread'[avg_price_eur_mwh] * [Tagesverbrauch (Auswahl)])",
     "#,##0", "Lastverschiebung"),
    ("Ersparnis Lastverschiebung (€)",
     "[Tagesverbrauch (Auswahl)] * [Verschiebung (Auswahl)] * SUM('v_daily_price_spread'[spread_eur_mwh])",
     "#,##0", "Lastverschiebung"),
    ("Ersparnis (%)",
     "DIVIDE([Ersparnis Lastverschiebung (€)], [Stromkosten ohne Verschiebung (€)])", "0.0%",
     "Lastverschiebung"),
    ("Datenstand", f'"Datenstand: " & FORMAT(CALCULATE(MAX({F}[ts_local]), REMOVEFILTERS()), "dd.MM.yyyy")', None, "Info"),
    ("Auswahl Zeitraum",
     "VAR n = COUNTROWS(VALUES('dim_date'[year])) RETURN "
     "IF(ISFILTERED('dim_date'[year]) && n = 1, \"Auswahl: Jahr \" & SELECTEDVALUE('dim_date'[year]), "
     "IF(ISFILTERED('dim_date'[year]), \"Auswahl: \" & CONCATENATEX(VALUES('dim_date'[year]), "
     "'dim_date'[year], \", \", 'dim_date'[year], ASC), \"Auswahl: alle Jahre\"))", None, "Info"),
    # --- year-over-year deltas (text + colour, used for live KPI cards) --------------
    ("Δ Strompreis",
     "VAR cur = [Ø Strompreis (€/MWh)] VAR prev = [Ø Strompreis Vorjahr (€/MWh)] "
     "VAR d = DIVIDE(cur - prev, prev) RETURN "
     "IF(NOT HASONEVALUE('dim_date'[year]), \"Jahr wählen → Vorjahresvergleich\", "
     "IF(ISBLANK(prev), \"kein Vorjahr in den Daten\", "
     "IF(d >= 0, \"▲ \", \"▼ \") & FORMAT(d, \"+0.0%;-0.0%\") & \" ggü. Vorjahr\"))", None, "Vorjahr"),
    ("Δ Strompreis Farbe",
     "VAR d = [Ø Strompreis (€/MWh)] - [Ø Strompreis Vorjahr (€/MWh)] RETURN "
     "IF(NOT HASONEVALUE('dim_date'[year]) || ISBLANK([Ø Strompreis Vorjahr (€/MWh)]), \"#5F6B7A\", "
     "IF(d > 0, \"#dc3c3d\", \"#0a8a1f\"))", None, "Vorjahr"),
    ("Δ Negative Stunden",
     f"VAR cur = [Stunden mit negativem Preis] "
     f"VAR prevRows = CALCULATE(COUNTROWS({F}), SAMEPERIODLASTYEAR('dim_date'[full_date])) "
     f"VAR prev = CALCULATE([Stunden mit negativem Preis], SAMEPERIODLASTYEAR('dim_date'[full_date])) RETURN "
     "IF(NOT HASONEVALUE('dim_date'[year]), \"Jahr wählen → Vorjahresvergleich\", "
     "IF(ISBLANK(prevRows), \"kein Vorjahr in den Daten\", "
     "IF(cur >= prev, \"▲ \", \"▼ \") & FORMAT(cur - prev, \"+#,##0;-#,##0\") & \" Std. ggü. Vorjahr\"))",
     None, "Vorjahr"),
    ("Δ Erneuerbaren-Anteil",
     "VAR cur = [Erneuerbaren-Anteil] "
     "VAR prev = CALCULATE([Erneuerbaren-Anteil], SAMEPERIODLASTYEAR('dim_date'[full_date])) RETURN "
     "IF(NOT HASONEVALUE('dim_date'[year]), \"Jahr wählen → Vorjahresvergleich\", "
     "IF(ISBLANK(prev), \"kein Vorjahr in den Daten\", "
     "IF(cur >= prev, \"▲ \", \"▼ \") & FORMAT((cur - prev) * 100, \"+0.0;-0.0\") & \" Prozentpunkte\"))",
     None, "Vorjahr"),
    ("Δ Erneuerbaren-Anteil Farbe",
     "VAR prev = CALCULATE([Erneuerbaren-Anteil], SAMEPERIODLASTYEAR('dim_date'[full_date])) RETURN "
     "IF(NOT HASONEVALUE('dim_date'[year]) || ISBLANK(prev), \"#5F6B7A\", "
     "IF([Erneuerbaren-Anteil] >= prev, \"#0a8a1f\", \"#dc3c3d\"))", None, "Vorjahr"),
    ("Δ Stromverbrauch",
     "VAR cur = [Stromverbrauch (TWh)] "
     "VAR prev = CALCULATE([Stromverbrauch (TWh)], SAMEPERIODLASTYEAR('dim_date'[full_date])) "
     "VAR d = DIVIDE(cur - prev, prev) RETURN "
     "IF(NOT HASONEVALUE('dim_date'[year]), \"Jahr wählen → Vorjahresvergleich\", "
     "IF(ISBLANK(prev), \"kein Vorjahr in den Daten\", "
     "IF(d >= 0, \"▲ \", \"▼ \") & FORMAT(d, \"+0.0%;-0.0%\") & \" ggü. Vorjahr\"))", None, "Vorjahr"),
    # --- data quality ------------------------------------------------------------
    ("DQ Checks PASS", "CALCULATE(COUNTROWS('v_dq_latest'), 'v_dq_latest'[status] = \"PASS\") + 0", "0",
     "Datenqualität"),
    ("DQ Checks WARN", "CALCULATE(COUNTROWS('v_dq_latest'), 'v_dq_latest'[status] = \"WARN\") + 0", "0",
     "Datenqualität"),
    ("DQ Checks FAIL", "CALCULATE(COUNTROWS('v_dq_latest'), 'v_dq_latest'[status] = \"FAIL\") + 0", "0",
     "Datenqualität"),
]


def m_expression(table: str, cols: list) -> list[str]:
    names = ", ".join(f'"{c[0]}"' for c in cols)
    types = ", ".join(f'{{"{c[0]}", {c[2] or M_TYPE[c[1]]}}}' for c in cols)
    return [
        "let",
        "    // ODBC instead of the MySQL connector: works without registering Connector/NET",
        '    Source = Odbc.DataSource("driver={" & MySQLOdbcDriver & "};server=" & MySQLServer'
        ' & ";port=3306;database=" & MySQLDatabase, [HierarchicalNavigation=true]),',
        "    Database = Source{[Name=MySQLDatabase]}[Data],",
        f'    Data = Database{{[Name="{table}"]}}[Data],',
        f"    Selected = Table.SelectColumns(Data, {{{names}}}),",
        f"    Typed = Table.TransformColumnTypes(Selected, {{{types}}})",
        "in",
        "    Typed",
    ]


def build_source_table(table: str, cols: list) -> dict:
    columns = []
    for name, dtype, _, fmt, hidden, extra in cols:
        col = {"name": name, "dataType": dtype, "sourceColumn": name}
        if fmt:
            col["formatString"] = fmt
        if hidden:
            col["isHidden"] = True
        if dtype == TXT or hidden:
            col["summarizeBy"] = "none"
        col.update(extra)
        columns.append(col)
    tbl = {
        "name": table,
        "columns": columns,
        "partitions": [{"name": table, "mode": "import",
                        "source": {"type": "m", "expression": m_expression(table, cols)}}],
    }
    if table == "dim_date":
        tbl["dataCategory"] = "Time"
    return tbl


def calculated_table(name: str, dax: str, col_name: str, source_col: str, dtype: str,
                     fmt: str | None = None, hidden: bool = False) -> dict:
    col = {"type": "calculatedTableColumn", "name": col_name, "dataType": dtype,
           "isNameInferred": False, "isDataTypeInferred": True, "sourceColumn": source_col,
           "summarizeBy": "none"}
    if fmt:
        col["formatString"] = fmt
    if hidden:
        col["isHidden"] = True
    return {"name": name, "columns": [col],
            "partitions": [{"name": name, "mode": "import",
                            "source": {"type": "calculated", "expression": dax}}]}


def build_model() -> dict:
    tables = [build_source_table(t, c) for t, c in SOURCE_TABLES.items()]

    measures_table = calculated_table("Kennzahlen", 'ROW("Hilfsspalte", 0)', "Hilfsspalte",
                                      "[Hilfsspalte]", INT, hidden=True)
    measures_table["measures"] = [
        {"name": n, "expression": dax, "displayFolder": folder, **({"formatString": fmt} if fmt else {})}
        for n, dax, fmt, folder in MEASURES
    ]
    tables.append(measures_table)
    tables.append(calculated_table("Tagesverbrauch", "GENERATESERIES(10, 500, 10)",
                                   "Tagesverbrauch (MWh)", "[Value]", INT, "#,##0"))
    tables.append(calculated_table("Lastverschiebung", "GENERATESERIES(0, 0.25, 0.05)",
                                   "Lastverschiebung (%)", "[Value]", DBL, "0%"))

    return {
        "compatibilityLevel": 1550,
        "model": {
            "culture": "de-DE",
            "sourceQueryCulture": "de-DE",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
            "tables": tables,
            "relationships": [
                {"name": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{a}.{b}-{c}.{d}")),
                 "fromTable": a, "fromColumn": b, "toTable": c, "toColumn": d}
                for a, b, c, d in RELATIONSHIPS
            ],
            "expressions": [
                {"name": "MySQLServer", "kind": "m",
                 "expression": '"localhost" meta [IsParameterQuery=true, Type="Text", '
                               'IsParameterQueryRequired=true]'},
                {"name": "MySQLOdbcDriver", "kind": "m",
                 "expression": '"MySQL ODBC 9.7 Unicode Driver" meta [IsParameterQuery=true, '
                               'Type="Text", IsParameterQueryRequired=true]'},
                {"name": "MySQLDatabase", "kind": "m",
                 "expression": '"energy_market" meta [IsParameterQuery=true, Type="Text", '
                               'IsParameterQueryRequired=true]'},
            ],
            "annotations": [
                {"name": "__PBI_TimeIntelligenceEnabled", "value": "0"},
                {"name": "PBI_QueryOrder",
                 "value": json.dumps(["MySQLServer", "MySQLDatabase", "MySQLOdbcDriver", *SOURCE_TABLES.keys()])},
            ],
        },
    }


# =============================================================================
# 2. REPORT
# =============================================================================
# Colours: validated with the dataviz palette checker (colour-blind safe for
# neighbouring series). Every entity keeps its colour on every page.
NAVY, NAVY_HOVER, TEXT, MUTED = "#14213D", "#22345A", "#14213D", "#5F6B7A"
PAGE_BG, CARD_BG, BORDER = "#F4F6FA", "#FFFFFF", "#E3E8EF"
CHART_BG, CHART_BORDER, GRID = "#EAF1FC", "#C7D8F0", "#CFDCEF"     # tinted chart cards
KPI_BG, KPI_BORDER = "#D9E7FB", "#B5CCEE"                           # slightly stronger tint for KPI cards
BLUE, YELLOW, GREEN, MAGENTA, VIOLET, ORANGE, RED, AQUA = (
    "#257de0", "#f2a600", "#008a17", "#ee7fac", "#6a4ce2", "#f47230", "#ec4647", "#00b894")
GROUP_COLORS = {"Wind": BLUE, "Solar": YELLOW, "Biomasse & Wasser": GREEN,
                "Sonstige": MAGENTA, "Kohle": VIOLET, "Erdgas": ORANGE}
CATEGORY_COLORS = {"Erneuerbar": GREEN, "Konventionell": VIOLET, "Speicher": MAGENTA}
SEASON_COLORS = {"Frühling": GREEN, "Herbst": RED, "Sommer": YELLOW, "Winter": BLUE}
DRIVER_COLORS = {"Solar": YELLOW, "Wind": BLUE}
STATUS = {"PASS": "#0aac23", "WARN": "#d28e05", "FAIL": "#dc3c3d"}

SIDEBAR_W, X0, CONTENT_W = 200, 220, 1040
BG_IMAGE = "energiemarkt_background.png"


def lit(value) -> dict:
    if isinstance(value, bool):
        v = "true" if value else "false"
    elif isinstance(value, (int, float)):
        v = f"{value}D"
    else:
        v = "'" + str(value).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": v}}}


def solid(color: str) -> dict:
    return {"solid": {"color": lit(color)}}


def series_color(table: str, column: str, value: str, color: str) -> dict:
    """dataPoint colour for one value of a legend/category column (colour follows the entity)."""
    return {"properties": {"fill": solid(color)},
            "selector": {"data": [{"scopeId": {"Comparison": {
                "ComparisonKind": 0,
                "Left": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": column}},
                "Right": {"Literal": {"Value": "'" + value.replace("'", "''") + "'"}}}}}]}}


def measure_color(measure: str, color: str) -> dict:
    return {"properties": {"fill": solid(color)}, "selector": {"metadata": f"Kennzahlen.{measure}"}}


class Visual:
    """One visual container in the report.json (legacy layout) format."""
    counter = 0

    def __init__(self, vtype, x, y, w, h, title=None, **roles):
        Visual.counter += 1
        self.vtype, self.pos, self.title = vtype, (x, y, w, h), title
        self.roles = roles              # role -> list of ("m"|"c", table, field)
        self.objects, self.vc, self.extra = {}, {}, {}
        self.order_by = None
        self.card_style = True

    def sort_by(self, table, column, ascending=True):
        self.order_by = (table, column, 1 if ascending else 2)
        return self

    def rename(self, names: dict):
        """Display names for columns in this visual (table headers)."""
        self.extra["columnProperties"] = {f"{tbl}.{col}": {"displayName": dn}
                                          for (tbl, col), dn in names.items()}
        return self

    def colors(self, entries: list):
        self.objects["dataPoint"] = entries
        return self

    def style(self, **objects):
        self.objects.update(objects)
        return self

    def _query(self):
        aliases, select, projections = {}, [], {}

        def alias(table):
            if table not in aliases:
                aliases[table] = f"t{len(aliases)}"
            return aliases[table]

        for role, fields in self.roles.items():
            projections[role] = []
            for pos, (kind, table, field) in enumerate(fields):
                ref = {"Expression": {"SourceRef": {"Source": alias(table)}}, "Property": field}
                name = f"{table}.{field}"
                if name not in [s["Name"] for s in select]:
                    select.append({"Measure" if kind == "m" else "Column": ref, "Name": name})
                proj = {"queryRef": name}
                if kind == "c" and (role == "Values" or (role == "Category" and pos == 0)):
                    proj["active"] = True
                projections[role].append(proj)
        query = {"Version": 2, "Select": select}
        if self.order_by:
            t, c, direction = self.order_by
            kind = "Measure" if t == K else "Column"
            query["OrderBy"] = [{"Direction": direction, "Expression": {kind: {
                "Expression": {"SourceRef": {"Source": alias(t)}}, "Property": c}}}]
        query["From"] = [{"Name": a, "Entity": t, "Type": 0} for t, a in aliases.items()]
        return projections, query

    def _config(self, single: dict) -> dict:
        x, y, w, h = self.pos
        z = Visual.counter * 10
        vc = dict(self.vc)
        if self.card_style:
            vc.setdefault("background", [{"properties": {"show": lit(True), "color": solid(CHART_BG),
                                                         "transparency": lit(0)}}])
            vc.setdefault("border", [{"properties": {"show": lit(True), "color": solid(CHART_BORDER),
                                                     "radius": lit(10)}}])
            vc.setdefault("dropShadow", [{"properties": {"show": lit(True), "color": solid("#9DB4D6"),
                                                         "transparency": lit(70)}}])
        if self.title:
            vc["title"] = [{"properties": {"show": lit(True), "text": lit(self.title),
                                           "fontColor": solid(TEXT), "fontSize": lit(11)}}]
        if vc:
            single["vcObjects"] = vc
        return {"name": f"v{Visual.counter:03d}{uuid.uuid4().hex[:12]}",
                "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h}}],
                "singleVisual": single}

    def to_container(self) -> dict:
        x, y, w, h = self.pos
        single = {"visualType": self.vtype, "drillFilterOtherVisuals": True}
        if self.roles:
            single["projections"], single["prototypeQuery"] = self._query()
        uses_month = any(f == MONTH for fields in self.roles.values() for f in fields)
        if uses_month and self.vtype not in ("tableEx", "slicer", "card"):
            self.objects.setdefault("categoryAxis", [{"properties": {
                "showAxisTitle": lit(False), "preferredCategoryWidth": lit(4),
                "innerPadding": lit(25)}}])
        if self.vtype in ("lineChart", "columnChart", "clusteredColumnChart", "clusteredBarChart"):
            self.objects.setdefault("valueAxis", [{"properties": {
                "showAxisTitle": lit(False), "gridlineColor": solid(GRID)}}])
            self.objects.setdefault("categoryAxis", [{"properties": {"showAxisTitle": lit(False)}}])
        if self.objects:
            single["objects"] = self.objects
        single.update(self.extra)
        config = self._config(single)
        z = config["layouts"][0]["position"]["z"]
        return {"x": x, "y": y, "z": z, "width": w, "height": h,
                "config": json.dumps(config, ensure_ascii=False), "filters": "[]"}


class TextBox(Visual):
    def __init__(self, x, y, w, h, lines, background=None):
        """lines: list of (text, size_pt, bold, color)"""
        super().__init__("textbox", x, y, w, h)
        self.lines = lines
        self.card_style = False
        if background:
            self.vc["background"] = [{"properties": {"show": lit(True), "color": solid(background),
                                                     "transparency": lit(0)}}]
            if background == CARD_BG:
                self.vc["border"] = [{"properties": {"show": lit(True), "color": solid(BORDER),
                                                     "radius": lit(10)}}]

    def to_container(self) -> dict:
        x, y, w, h = self.pos
        paragraphs = [{"textRuns": [{"value": text, "textStyle": {
            "fontSize": f"{size}pt", "fontWeight": "bold" if bold else "normal", "color": color}}]}
            for text, size, bold, color in self.lines]
        single = {"visualType": "textbox", "drillFilterOtherVisuals": True,
                  "objects": {"general": [{"properties": {"paragraphs": paragraphs}}]}}
        config = self._config(single)
        z = config["layouts"][0]["position"]["z"]
        return {"x": x, "y": y, "z": z, "width": w, "height": h,
                "config": json.dumps(config, ensure_ascii=False), "filters": "[]"}


class NavButton(Visual):
    """Page navigation button in the sidebar."""

    def __init__(self, x, y, w, h, label, target_section, active):
        super().__init__("actionButton", x, y, w, h)
        self.card_style = False
        fill = BLUE if active else NAVY_HOVER
        text_color = "#FFFFFF" if active else "#C9D3E3"
        self.objects = {
            "icon": [{"properties": {"shapeType": lit("blank")}, "selector": {"id": "default"}}],
            "text": [{"properties": {"show": lit(True)}},
                     {"properties": {"text": lit(label), "fontColor": solid(text_color),
                                     "fontSize": lit(11), "horizontalAlignment": lit("left"),
                                     "leftMargin": lit(16), "bold": lit(active)},
                      "selector": {"id": "default"}},
                     {"properties": {"fontColor": solid("#FFFFFF")}, "selector": {"id": "hover"}}],
            "fill": [{"properties": {"show": lit(True)}},
                     {"properties": {"fillColor": solid(fill), "transparency": lit(0 if active else 100)},
                      "selector": {"id": "default"}},
                     {"properties": {"fillColor": solid(BLUE if active else NAVY_HOVER),
                                     "transparency": lit(0)}, "selector": {"id": "hover"}}],
            "outline": [{"properties": {"show": lit(False)}}],
        }
        self.vc = {"visualLink": [{"properties": {"show": lit(True), "type": lit("PageNavigation"),
                                                  "navigationSection": lit(target_section)}}]}


K = "Kennzahlen"
M = lambda name: ("m", K, name)                       # measure
C = lambda table, col: ("c", table, col)              # column
MONTH = C("dim_date", "month_start")

PAGE_NAMES = ["Übersicht", "Erzeugungsmix", "Negative Preise", "Tagesprofil",
              "Lastverschiebung", "Datenqualität"]
SECTION_IDS = {n: f"ReportSection{i:02d}{uuid.uuid5(uuid.NAMESPACE_DNS, n).hex[:12]}"
               for i, n in enumerate(PAGE_NAMES)}
NAV_ICONS = {"Übersicht": "▦", "Erzeugungsmix": "◔", "Negative Preise": "▼",
             "Tagesprofil": "◷", "Lastverschiebung": "⇄", "Datenqualität": "✓"}


def sidebar(active_page: str) -> list:
    items = [TextBox(4, 2, SIDEBAR_W - 8, 42, [("⚡ Energiemarkt", 17, True, "#FFFFFF")]),
             TextBox(4, 32, SIDEBAR_W - 8, 34, [("Deutschland · Strommarktdaten", 9, False, "#9FB0C8")])]
    sel = Visual("card", 8, 60, SIDEBAR_W - 16, 24, Values=[M("Auswahl Zeitraum")])
    sel.card_style = False
    sel.style(labels=[{"properties": {"color": solid("#F2C14E"), "fontSize": lit(9)}}],
              categoryLabels=[{"properties": {"show": lit(False)}}])
    sel.vc = {"background": [{"properties": {"show": lit(False)}}]}
    items.append(sel)
    for i, name in enumerate(PAGE_NAMES):
        items.append(NavButton(12, 104 + i * 50, SIDEBAR_W - 24, 42, f"{NAV_ICONS[name]}   {name}",
                               SECTION_IDS[name], name == active_page))
    stand = Visual("card", 12, 596, SIDEBAR_W - 24, 36, Values=[M("Datenstand")])
    stand.card_style = False
    stand.style(labels=[{"properties": {"color": solid("#C9D3E3"), "fontSize": lit(9)}}],
                categoryLabels=[{"properties": {"show": lit(False)}}])
    stand.vc = {"background": [{"properties": {"show": lit(False)}}]}
    items += [stand, TextBox(6, 632, SIDEBAR_W - 12, 84, [
        ("Quelle: Bundesnetzagentur", 8, False, "#9FB0C8"),
        ("SMARD.de · CC BY 4.0", 8, False, "#9FB0C8"),
        ("Python → MySQL → Power BI", 8, False, "#9FB0C8")])]
    return items


def header(title, subtitle, width=520):
    return [TextBox(X0 - 4, 4, width, 44, [(title, 18, True, "#FFFFFF")]),
            TextBox(X0 - 4, 37, width, 40, [(subtitle, 10, False, "#D6E4FF")])]


def slicer(x, y, w, h, table, col, title, sync_group=None, single=False):
    v = Visual("slicer", x, y, w, h, title=title, Values=[C(table, col)])
    v.objects = {"data": [{"properties": {"mode": lit("Dropdown")}}],
                 "header": [{"properties": {"show": lit(False)}}],
                 "items": [{"properties": {"fontColor": solid(TEXT), "textSize": lit(10)}}]}
    if single:
        v.objects["selection"] = [{"properties": {"singleSelect": lit(True)}}]
    if sync_group:   # same group on every page = slicer selection is kept when switching pages
        v.extra["syncGroup"] = {"groupName": sync_group, "fieldChanges": True, "filterChanges": True}
    return v


def year_slicer():
    """Horizontal year buttons on the header band, synced across all pages."""
    v = Visual("slicer", X0 + CONTENT_W - 290, 22, 290, 46, Values=[C("dim_date", "year")])
    v.card_style = False
    v.objects = {"data": [{"properties": {"mode": lit("Basic")}}],
                 "general": [{"properties": {"orientation": lit(1), "outlineWeight": lit(0)}}],
                 "header": [{"properties": {"show": lit(False)}}],
                 "items": [{"properties": {"fontColor": solid(TEXT), "background": solid("#FFFFFF"),
                                           "textSize": lit(11), "outline": lit("None")}}],
                 "selection": [{"properties": {"selectAllCheckboxEnabled": lit(False),
                                               "singleSelect": lit(False)}}]}
    v.vc = {"background": [{"properties": {"show": lit(False)}}]}
    v.extra["syncGroup"] = {"groupName": "Jahr", "fieldChanges": True, "filterChanges": True}
    return v


def measure_expr(name: str) -> dict:
    return {"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": K}}, "Property": name}}}


def card(x, y, w, h, measure, value_color=TEXT):
    v = Visual("card", x, y, w, h, title=measure, Values=[M(measure)])
    # euro amounts: auto units (K / M) with 2 decimals -> "14.34M", independent of the PC's digit grouping
    units = {"labelDisplayUnits": lit(0), "labelPrecision": lit(2)} if "(€)" in measure else {}
    v.style(labels=[{"properties": {"color": solid(value_color), "fontSize": lit(24), **units}}],
            categoryLabels=[{"properties": {"show": lit(False)}}])
    v.vc["title"] = [{"properties": {"show": lit(True), "text": lit(measure), "fontColor": solid("#34507F"),
                                     "fontSize": lit(10)}}]
    v.vc["background"] = [{"properties": {"show": lit(True), "color": solid(KPI_BG), "transparency": lit(0)}}]
    v.vc["border"] = [{"properties": {"show": lit(True), "color": solid(KPI_BORDER), "radius": lit(10)}}]
    v.title = None
    return v


def delta(x, y, w, measure, color_measure=None):
    """Small text under a KPI value: change vs. previous year, coloured by a DAX measure."""
    v = Visual("card", x, y, w, 24, Values=[M(measure)])
    v.card_style = False
    color = {"solid": {"color": measure_expr(color_measure)}} if color_measure else solid(MUTED)
    v.style(labels=[{"properties": {"color": color, "fontSize": lit(9)}}],
            categoryLabels=[{"properties": {"show": lit(False)}}])
    v.vc = {"background": [{"properties": {"show": lit(False)}}]}
    return v


def kpi_row(measures, y=98, h=100, colors=None, deltas=None):
    n, gap = len(measures), 13
    w = (CONTENT_W - gap * (n - 1)) / n
    out = []
    for i, m in enumerate(measures):
        x = round(X0 + i * (w + gap))
        out.append(card(x, y, round(w), h, m, (colors or {}).get(m, TEXT)))
        if deltas and m in deltas:
            out.append(delta(x + 6, y + h - 28, round(w) - 12, *deltas[m]))
    return out


def legend_top():
    return [{"properties": {"show": lit(True), "position": lit("Top"), "showTitle": lit(False),
                            "labelColor": solid(MUTED)}}]


def thin_lines():
    return [{"properties": {"strokeWidth": lit(2), "showMarker": lit(False)}}]


def single_color(color):
    return [{"properties": {"fill": solid(color)}}]


def pages() -> list[tuple[str, list]]:
    half_w = (CONTENT_W - 10) // 2
    x2 = X0 + half_w + 10

    p1 = header("Strommarkt Deutschland – Übersicht",
                "Day-Ahead-Großhandelspreis, Verbrauch und Erneuerbaren-Anteil") + [
        year_slicer(),
        *kpi_row(["Ø Strompreis (€/MWh)", "Stunden mit negativem Preis",
                  "Erneuerbaren-Anteil", "Stromverbrauch (TWh)"],
                 deltas={"Ø Strompreis (€/MWh)": ("Δ Strompreis", "Δ Strompreis Farbe"),
                         "Stunden mit negativem Preis": ("Δ Negative Stunden", None),
                         "Erneuerbaren-Anteil": ("Δ Erneuerbaren-Anteil", "Δ Erneuerbaren-Anteil Farbe"),
                         "Stromverbrauch (TWh)": ("Δ Stromverbrauch", None)}),
        Visual("lineChart", X0, 210, half_w, 245, "Ø Strompreis pro Monat (€/MWh)",
               Category=[MONTH], Y=[M("Ø Strompreis (€/MWh)")],
               Tooltips=[M("Min. Strompreis (€/MWh)"), M("Max. Strompreis (€/MWh)"),
                         M("Erneuerbaren-Anteil")]).sort_by("dim_date", "month_start")
        .style(lineStyles=thin_lines()).colors([measure_color("Ø Strompreis (€/MWh)", BLUE)]),
        Visual("clusteredColumnChart", x2, 210, half_w, 245, "Erneuerbaren-Anteil pro Monat",
               Category=[MONTH], Y=[M("Erneuerbaren-Anteil")],
               Tooltips=[M("Solar-Anteil"), M("Wind-Anteil")]).sort_by("dim_date", "month_start")
        .colors(single_color(GREEN)),
        Visual("clusteredColumnChart", X0, 467, CONTENT_W, 240,
               "Stunden mit negativem Strompreis pro Monat",
               Category=[MONTH], Y=[M("Stunden mit negativem Preis")],
               Tooltips=[M("Min. Strompreis (€/MWh)"), M("Anteil negativer Stunden")]
               ).sort_by("dim_date", "month_start")
        .colors(single_color(BLUE)),
    ]

    p2 = header("Erzeugungsmix", "Stromerzeugung nach Energieträger in GWh – Klick auf ein Segment filtert die Seite") + [
        year_slicer(),
        Visual("columnChart", X0, 100, 690, 607, "Erzeugung pro Monat nach Energieträger (GWh)",
               Category=[MONTH], Y=[M("Erzeugung (GWh)")],
               Series=[C("dim_series", "group_de")]).sort_by("dim_date", "month_start")
        .style(legend=legend_top())
        .colors([series_color("dim_series", "group_de", g, c) for g, c in GROUP_COLORS.items()]),
        Visual("donutChart", X0 + 702, 100, CONTENT_W - 702, 280, "Erneuerbar vs. Konventionell",
               Category=[C("dim_series", "category")], Y=[M("Erzeugung (GWh)")])
        .style(legend=legend_top(),
               labels=[{"properties": {"show": lit(True), "labelStyle": lit("Percent of total"),
                                       "color": solid(TEXT)}}])
        .colors([series_color("dim_series", "category", g, c) for g, c in CATEGORY_COLORS.items()]),
        Visual("clusteredBarChart", X0 + 702, 392, CONTENT_W - 702, 315, "Erzeugung nach Energieträger (GWh) – Drilldown ⤵",
               Category=[C("dim_series", "group_de"), C("dim_series", "name_de")],
               Y=[M("Erzeugung (GWh)")])
        .sort_by(K, "Erzeugung (GWh)", ascending=False)
        .style(labels=[{"properties": {"show": lit(True), "color": solid(TEXT)}}])
        .colors([series_color("dim_series", "group_de", g, c) for g, c in GROUP_COLORS.items()]),
    ]

    p3 = header("Negative Strompreise", "Wann ist Strom negativ – und warum? Solar- vs. Windüberschuss") + [
        year_slicer(),
        *kpi_row(["Stunden mit negativem Preis", "Anteil negativer Stunden", "Min. Strompreis (€/MWh)"]),
        Visual("clusteredColumnChart", X0, 210, half_w, 245, "Negative Stunden nach Uhrzeit",
               Category=[C("fact_market_hourly", "hour_of_day")],
               Y=[M("Stunden mit negativem Preis")]).sort_by("fact_market_hourly", "hour_of_day")
        .colors(single_color(BLUE)),
        Visual("columnChart", x2, 210, half_w, 245, "Negative Stunden pro Monat nach Haupttreiber",
               Category=[MONTH], Y=[M("Negative Stunden (Detail)")],
               Series=[C("v_negative_price_hours", "main_driver")]).sort_by("dim_date", "month_start")
        .style(legend=legend_top())
        .colors([series_color("v_negative_price_hours", "main_driver", g, c) for g, c in DRIVER_COLORS.items()]),
        Visual("tableEx", X0, 467, CONTENT_W, 240, "Alle Stunden mit negativem Preis (sortiert nach Preis)",
               Values=[C("v_negative_price_hours", "ts_local"), C("v_negative_price_hours", "price_eur_mwh"),
                       C("v_negative_price_hours", "solar_pct_of_load"),
                       C("v_negative_price_hours", "wind_pct_of_load"),
                       C("v_negative_price_hours", "main_driver")]
               ).sort_by("v_negative_price_hours", "price_eur_mwh")
        .rename({("v_negative_price_hours", "ts_local"): "Zeitpunkt",
                 ("v_negative_price_hours", "price_eur_mwh"): "Preis (€/MWh)",
                 ("v_negative_price_hours", "solar_pct_of_load"): "Solar (% des Verbrauchs)",
                 ("v_negative_price_hours", "wind_pct_of_load"): "Wind (% des Verbrauchs)",
                 ("v_negative_price_hours", "main_driver"): "Haupttreiber"}),
    ]

    p4 = header("Tagesprofil", "Ø Strompreis und Erzeugung je Stunde – wann ist Strom günstig?") + [
        slicer(X0 + CONTENT_W - 500, 16, 200, 62, "dim_date", "season_de", "Jahreszeit"),
        year_slicer(),
        Visual("lineChart", X0, 100, CONTENT_W, 360, "Ø Strompreis nach Uhrzeit und Jahreszeit (€/MWh)",
               Category=[C("fact_market_hourly", "hour_of_day")], Y=[M("Ø Strompreis (€/MWh)")],
               Series=[C("dim_date", "season_de")]).sort_by("fact_market_hourly", "hour_of_day")
        .style(lineStyles=thin_lines(), legend=legend_top())
        .colors([series_color("dim_date", "season_de", g, c) for g, c in SEASON_COLORS.items()]),
        Visual("lineChart", X0, 472, CONTENT_W, 235, "Ø Solar, Wind und Verbrauch nach Uhrzeit (MWh)",
               Category=[C("fact_market_hourly", "hour_of_day")],
               Y=[M("Ø Solar (MWh/h)"), M("Ø Wind (MWh/h)"), M("Ø Verbrauch (MWh/h)")]
               ).sort_by("fact_market_hourly", "hour_of_day")
        .style(lineStyles=thin_lines(), legend=legend_top())
        .colors([measure_color("Ø Solar (MWh/h)", YELLOW), measure_color("Ø Wind (MWh/h)", BLUE),
                 measure_color("Ø Verbrauch (MWh/h)", RED)]),
    ]

    p5 = header("Lastverschiebung",
                "Szenario: Verbrauch in günstige Stunden verschieben", width=320) + [
        slicer(X0 + CONTENT_W - 710, 16, 200, 62, "Tagesverbrauch", "Tagesverbrauch (MWh)",
               "Tagesverbrauch (MWh)", single=True),
        slicer(X0 + CONTENT_W - 500, 16, 200, 62, "Lastverschiebung", "Lastverschiebung (%)",
               "Verschobener Anteil", single=True),
        year_slicer(),
        *kpi_row(["Stromkosten ohne Verschiebung (€)", "Ersparnis Lastverschiebung (€)",
                  "Ersparnis (%)", "Ø Tages-Spread (€/MWh)"],
                 colors={"Ersparnis Lastverschiebung (€)": GREEN, "Ersparnis (%)": GREEN}),
        Visual("clusteredColumnChart", X0, 210, CONTENT_W, 323, "Ersparnis pro Monat (€)",
               Category=[MONTH], Y=[M("Ersparnis Lastverschiebung (€)")]).sort_by("dim_date", "month_start")
        .colors(single_color(GREEN)),
        TextBox(X0, 545, CONTENT_W, 162, [
            ("So funktioniert das Szenario", 11, True, TEXT),
            ("• Annahme: gleichmäßiger Verbrauch über 24 Stunden, Einkauf zum Day-Ahead-Preis.", 10, False, MUTED),
            ("• Ersparnis pro Tag = verschobene MWh × (Ø Preis der 6 teuersten − Ø Preis der 6 günstigsten Stunden).", 10, False, MUTED),
            ("• Maximal 25 % verschiebbar (6 von 24 Stunden). Netzentgelte, Steuern und Umlagen sind nicht enthalten.", 10, False, MUTED),
            ("• Oben rechts Tagesverbrauch und Anteil wählen – alle Werte rechnen sich sofort neu.", 10, False, MUTED),
        ], background=CARD_BG),
    ]

    p6 = header("Datenqualität", "Automatische Prüfungen des letzten Pipeline-Laufs") + [
        *kpi_row(["DQ Checks PASS", "DQ Checks WARN", "DQ Checks FAIL"],
                 colors={"DQ Checks PASS": STATUS["PASS"], "DQ Checks WARN": STATUS["WARN"],
                         "DQ Checks FAIL": STATUS["FAIL"]}),
        Visual("tableEx", X0, 210, CONTENT_W, 497, "Prüfergebnisse",
               Values=[C("v_dq_latest", "check_name"), C("v_dq_latest", "series_name"),
                       C("v_dq_latest", "status"), C("v_dq_latest", "detail"),
                       C("v_dq_latest", "checked_at")]).sort_by("v_dq_latest", "check_name")
        .rename({("v_dq_latest", "check_name"): "Prüfung", ("v_dq_latest", "series_name"): "Datenreihe",
                 ("v_dq_latest", "status"): "Status", ("v_dq_latest", "detail"): "Ergebnis",
                 ("v_dq_latest", "checked_at"): "Geprüft am"}),
    ]
    content = [p1, p2, p3, p4, p5, p6]
    return [(name, sidebar(name) + visuals) for name, visuals in zip(PAGE_NAMES, content)]


def build_report() -> dict:
    sections = []
    for i, (display, visuals) in enumerate(pages()):
        sections.append({
            "name": SECTION_IDS[display],
            "displayName": display, "displayOption": 1, "width": 1280, "height": 720,
            "config": json.dumps({"objects": {
                "background": [{"properties": {
                    "image": {"image": {
                        "name": lit(BG_IMAGE),
                        "url": {"expr": {"ResourcePackageItem": {
                            "PackageName": "RegisteredResources", "PackageType": 1, "ItemName": BG_IMAGE}}},
                        "scaling": lit("Fit")}},
                    "transparency": lit(0)}}],
                "outspace": [{"properties": {"color": solid("#E9EDF3")}}]}}),
            "filters": "[]",
            "visualContainers": [v.to_container() for v in visuals],
        })
    # same header Power BI Desktop writes itself when saving (version 5.37 + themeCollection)
    return {"config": json.dumps({"version": "5.37", "themeCollection": {}, "activeSectionIndex": 0,
                                  "linguisticSchemaSyncVersion": 2}),
            "layoutOptimization": 0,
            "resourcePackages": [{"resourcePackage": {
                "name": "RegisteredResources", "type": 1, "disabled": False,
                "items": [{"type": 100, "path": BG_IMAGE, "name": BG_IMAGE}]}}],
            "sections": sections}


# =============================================================================
# 3. WRITE FILES
# =============================================================================
def platform(kind: str) -> dict:
    return {"$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/"
                       "platformProperties/2.0.0/schema.json",
            "metadata": {"type": kind, "displayName": NAME},
            "config": {"version": "2.0",
                       "logicalId": str(uuid.uuid5(uuid.NAMESPACE_DNS, NAME + kind))}}


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    model_dir = OUT / f"{NAME}.SemanticModel"
    report_dir = OUT / f"{NAME}.Report"
    for d in (model_dir, report_dir):            # regenerate definition files, keep local cache
        for f in ("model.bim", "report.json", "definition.pbism", "definition.pbir", ".platform"):
            (d / f).unlink(missing_ok=True)

    write_json(OUT / f"{NAME}.pbip", {
        "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}})
    write_json(model_dir / "definition.pbism", {"version": "1.0", "settings": {}})
    write_json(model_dir / "model.bim", build_model())
    write_json(model_dir / ".platform", platform("SemanticModel"))
    write_json(report_dir / "definition.pbir", {
        "version": "1.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"},
                                               "byConnection": None}})
    write_json(report_dir / "report.json", build_report())
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from background import build as build_background
    build_background(report_dir / "StaticResources" / "RegisteredResources" / BG_IMAGE)
    write_json(report_dir / ".platform", platform("Report"))
    (OUT / ".gitignore").write_text("**/.pbi/localSettings.json\n", encoding="utf-8")
    print(f"Power BI project written to {OUT / (NAME + '.pbip')}")


if __name__ == "__main__":
    main()
