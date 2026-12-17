const groupByField = {
  fixture_id: "identification", date: "identification", referee: "identification",
  home_team: "teams", away_team: "teams", home_goals: "teams", away_goals: "teams",
  home_corners: "corners", away_corners: "corners",
  home_cards: "cards", away_cards: "cards",
  home_sont: "shots", away_sont: "shots", home_shots_total: "shots", away_shots_total: "shots",
};
const derivedNames = new Set(["total_corners", "total_cards", "home_shots_off", "away_shots_off"]);
const groupAliases = {
  identification: "identification", identificacion: "identification",
  teams: "teams", equipos: "teams", marcador: "teams",
  corners: "corners", corners_y_tiros_de_esquina: "corners",
  cards: "cards", tarjetas: "cards",
  shots: "shots", tiros: "shots",
};

export function normalizeMatchForm(data, competitionId) {
  if (data?.success !== true || data.competition !== competitionId ||
      !Array.isArray(data.teams) || !Array.isArray(data.fields) ||
      !Array.isArray(data.derivedFields)) throw new Error("Invalid form response");
  if (data.teams.some((team) => typeof team !== "string" || !team.trim()) ||
      new Set(data.teams).size !== data.teams.length) throw new Error("Invalid teams");

  const fields = data.fields.map((field) => {
    if (!field || typeof field.name !== "string" || typeof field.required !== "boolean") {
      throw new Error("Invalid field");
    }
    const rawGroup = String(field.group || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const group = groupByField[field.name] || groupAliases[rawGroup];
    let type = field.type;
    if (field.name === "home_team" || field.name === "away_team") type = "team";
    else if (type === "integer") type = "number";
    else if (type === "string") type = "text";
    if (!group || !["team", "number", "date", "text"].includes(type) || derivedNames.has(field.name)) {
      throw new Error("Unsupported field");
    }
    return { name: field.name, group, type, required: field.required };
  });
  if (new Set(fields.map((field) => field.name)).size !== fields.length) throw new Error("Duplicate fields");
  if (["date", "home_team", "away_team", "home_goals", "away_goals"]
    .some((name) => !fields.some((field) => field.name === name))) throw new Error("Missing match fields");
  const derivedFields = data.derivedFields.map((field) => {
    const name = typeof field === "string" ? field : field?.name;
    if (!derivedNames.has(name)) throw new Error("Unsupported derived field");
    return { name, type: "number" };
  });
  if (new Set(derivedFields.map((field) => field.name)).size !== derivedFields.length) throw new Error("Duplicate derived fields");
  return { fields, teams: data.teams, derivedFields };
}
