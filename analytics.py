"""Pure transformations for the Malaysia Population Lab 2 dashboard."""
from pathlib import Path
import pandas as pd

DATA_FILE = Path(__file__).resolve().parent / "data" / "malaysia_population_2024_2025.csv"
REQUIRED = {"state", "year", "population_million", "growth_pct"}


def load_population(path=DATA_FILE):
    data = pd.read_csv(path)
    if not REQUIRED.issubset(data.columns):
        raise ValueError(f"Data requires {sorted(REQUIRED)}")
    if data[list(REQUIRED)].isna().any().any() or data.duplicated(["state", "year"]).any():
        raise ValueError("Missing values or duplicate year/state data")
    data["year"] = data["year"].astype(int)
    data["population_million"] = pd.to_numeric(data["population_million"], errors="raise")
    data["growth_pct"] = pd.to_numeric(data["growth_pct"], errors="raise")
    return data


def selected_year(data, year, states=None):
    result = data.loc[data.year.eq(int(year))].copy()
    if states is not None:
        result = result[result.state.isin(states)]
    return result.sort_values("population_million", ascending=False).reset_index(drop=True)


def growth_categories(year_data, threshold=0.5):
    """Classify reported annual % growth, not migration or rounded population difference."""
    values = year_data.growth_pct
    return pd.DataFrame([
        {"category": f"Above {threshold:g}%", "count": int(values.gt(threshold).sum())},
        {"category": f"At or below {threshold:g}%", "count": int(values.le(threshold).sum())},
    ])


def national_total(data, year):
    """State numbers are rounded 0.1 million in the source, as is this sum."""
    return round(float(selected_year(data, year).population_million.sum()), 1)


def normalize_name(name):
    value = str(name).casefold().strip().replace("-", " ").replace(".", "")
    value = " ".join(value.split())
    aliases = {"malacca": "melaka", "penang": "pulau pinang", "negri sembilan": "negeri sembilan",
               "kuala lumpur": "wp kuala lumpur", "labuan": "wp labuan",
               "putrajaya": "wp putrajaya", "wilayah persekutuan kuala lumpur": "wp kuala lumpur",
               "wilayah persekutuan labuan": "wp labuan", "wilayah persekutuan putrajaya": "wp putrajaya"}
    return aliases.get(value, value)


def match_boundaries(features, population):
    """Return matching feature collection and state codes for accurate state choropleth."""
    pop_by_name = {normalize_name(row.state):row.state for row in population.itertuples()}
    matched = []
    for f in features:
        props = f.get("properties", {})
        for key in ("state", "name", "Name", "NAME_1", "name_en", "shapeName", "STATE", "NAME"):
            if key in props:
                name = normalize_name(props[key])
                if name in pop_by_name:
                    feat = dict(f)
                    feat["id"] = pop_by_name[name]
                    matched.append(feat)
                    break
    return {"type": "FeatureCollection", "features": matched}
