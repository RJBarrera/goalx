import { useTranslation } from "react-i18next";

function MatchPreview({ fields, values }) {
  const { t, i18n } = useTranslation();
  const locale = i18n.resolvedLanguage || "en";

  const formatValue = (field) => {
    const value = values[field.name];
    if (value === "" || value === undefined || value === null) return "—";
    if (field.type === "date" && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
      return new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeZone: "UTC" })
        .format(new Date(`${value}T00:00:00Z`));
    }
    if (field.type === "number") return new Intl.NumberFormat(locale).format(Number(value));
    return value;
  };

  return (
    <dl className="admin-matches__preview">
      {fields.map((field) => (
        <div key={field.name}>
          <dt>{t(`adminMatches.fields.${field.name}`, { defaultValue: field.name })}</dt>
          <dd>{formatValue(field)}</dd>
        </div>
      ))}
    </dl>
  );
}

export default MatchPreview;
