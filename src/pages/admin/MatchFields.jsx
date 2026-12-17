import { useTranslation } from "react-i18next";

function MatchFields({ fields, values, teams, onChange }) {
  const { t } = useTranslation();
  const groups = ["identification", "teams", "corners", "cards", "shots"];

  return (
    <>
      {groups.map((group) => {
        const groupFields = fields.filter((field) => field.group === group);
        if (!groupFields.length) return null;
        return (
          <section className="admin-matches__group" key={group}>
            <h3>{t(`adminMatches.groups.${group}`)}</h3>
            {group === "cards" && <p className="admin-matches__hint">{t("adminMatches.cardsHint")}</p>}
            <div className="admin-matches__grid">
              {groupFields.map((field) => {
                const label = t(`adminMatches.fields.${field.name}`, { defaultValue: field.name });
                return (
                  <label key={field.name} className="admin-matches__field">
                    <span>{label}{field.required ? " *" : ""}</span>
                    {field.type === "team" ? (
                      <select
                        required={field.required}
                        value={values[field.name] ?? ""}
                        onChange={(event) => onChange(field.name, event.target.value)}
                      >
                        <option value="">{t("adminMatches.selectTeam")}</option>
                        {teams.map((team) => <option key={team} value={team}>{team}</option>)}
                      </select>
                    ) : (
                      <input
                        type={field.type}
                        min={field.type === "number" ? (field.name === "fixture_id" ? 1 : 0) : undefined}
                        max={field.type === "number" ? (field.name === "fixture_id" ? Number.MAX_SAFE_INTEGER : 2147483647) : undefined}
                        step={field.type === "number" ? 1 : undefined}
                        required={field.required}
                        value={values[field.name] ?? ""}
                        onChange={(event) => onChange(field.name, event.target.value)}
                      />
                    )}
                  </label>
                );
              })}
            </div>
          </section>
        );
      })}
    </>
  );
}

export default MatchFields;
