const MAX_STAT = 2_147_483_647;

function validDate(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return false;
  const [, year, month, day] = match;
  const date = new Date(`${year}-${month}-${day}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

export function validateMatch(fields, values, teams) {
  for (const field of fields) {
    const value = String(values[field.name] ?? "").trim();
    if (!value) {
      if (field.required) return "invalidForm";
      continue;
    }
    if (field.type === "number") {
      const number = Number(value);
      if (!/^\d+$/.test(value) || !Number.isSafeInteger(number) ||
          (field.name === "fixture_id" ? number < 1 : number > MAX_STAT)) return "invalidForm";
    }
    if (field.type === "date" && !validDate(value)) return "invalidForm";
    if (field.type === "team" && !teams.includes(value)) return "invalidForm";
    if (field.type === "text" && [...value].length > 200) return "invalidForm";
  }
  if (values.home_team && values.away_team &&
      values.home_team.toLowerCase() === values.away_team.toLowerCase()) return "sameTeams";
  for (const name of ["corners", "cards"]) {
    const home = values[`home_${name}`];
    const away = values[`away_${name}`];
    if (home !== "" && home != null && away !== "" && away != null &&
        Number(home) + Number(away) > MAX_STAT) return "invalidForm";
  }
  for (const side of ["home", "away"]) {
    const total = values[`${side}_shots_total`];
    const onTarget = values[`${side}_sont`];
    if (total !== "" && total != null && onTarget !== "" && onTarget != null && Number(onTarget) > Number(total)) {
      return "shotsInvalid";
    }
  }
  return "";
}

export function prepareMatchValues(fields, values) {
  return Object.fromEntries(fields.flatMap((field) => {
    const value = String(values[field.name] ?? "").trim();
    return value ? [[field.name, field.type === "number" ? Number(value) : value]] : [];
  }));
}
