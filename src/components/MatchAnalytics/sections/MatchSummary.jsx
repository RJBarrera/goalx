// sections/MatchSummary.jsx
import { useTranslation } from "react-i18next";

const SUMMARY_TRANSLATION_PREFIX = "matchAnalytics.analytics.results.summary";

function formatProbability(probability, porcentaje, t) {
  if (probability === null) {
    return t(`${SUMMARY_TRANSLATION_PREFIX}.unavailable`);
  }

  return `${porcentaje(probability).toFixed(1)}%`;
}

export default function MatchSummary({ resumenProbabilidades, porcentaje }) {
  const { t } = useTranslation();

  if (!resumenProbabilidades) return null;

  const modelLabel = (model) => {
    const key = model === "ia" ? "aiModelShort" : "statisticalModelShort";
    return t(`${SUMMARY_TRANSLATION_PREFIX}.${key}`);
  };
  const highlights = resumenProbabilidades.destacados ?? [];

  const labelForPick = (type) => {
    const key =
      type === "consensus"
        ? "consensusLabel"
        : type === "ia"
          ? "aiPickLabel"
          : "statisticalPickLabel";
    return t(`${SUMMARY_TRANSLATION_PREFIX}.${key}`);
  };

  return (
    <div className="match-summary">
      {highlights.length > 0 ? (
        <ul
          className="match-summary-picks"
          aria-label={t(`${SUMMARY_TRANSLATION_PREFIX}.highlightsLabel`)}
        >
          {highlights.map((pick, index) => (
            <li key={`${pick.categoria}-${pick.seleccion}-${index}`}>
              <article className="match-summary-pick">
                <div className="match-summary-pick__heading">
                  <span className="match-summary-pick__category">
                    {pick.categoria}
                  </span>
                  <h3>{pick.seleccion}</h3>
                  <span
                    className={`match-summary-pick__status match-summary-pick__status--${pick.tipo}`}
                  >
                    {labelForPick(pick.tipo)}
                  </span>
                </div>

                <div className="match-summary-pick__models">
                  <div>
                    <span>{modelLabel("estadistico")}</span>
                    <strong>
                      {formatProbability(pick.clasico, porcentaje, t)}
                    </strong>
                  </div>
                  <div>
                    <span>{modelLabel("ia")}</span>
                    <strong>{formatProbability(pick.ia, porcentaje, t)}</strong>
                  </div>
                </div>
              </article>
            </li>
          ))}
        </ul>
      ) : (
        <p className="match-summary-empty">
          {t(`${SUMMARY_TRANSLATION_PREFIX}.noHighlights`)}
        </p>
      )}

      {(resumenProbabilidades.marcador || resumenProbabilidades.marcadorAi) && (
        <section
          className="match-summary-scores"
          aria-label={t(`${SUMMARY_TRANSLATION_PREFIX}.scorePredictionsLabel`)}
        >
          {resumenProbabilidades.marcador && (
            <article className="match-summary-score">
              <span>
                {t(`${SUMMARY_TRANSLATION_PREFIX}.mostProbableScoreTag`)}
              </span>
              <strong>{resumenProbabilidades.marcador.marcador}</strong>
              <small>
                {t(`${SUMMARY_TRANSLATION_PREFIX}.probabilityPercentage`, {
                  percentage: porcentaje(
                    resumenProbabilidades.marcador.probabilidad,
                  ).toFixed(1),
                })}
              </small>
            </article>
          )}

          {resumenProbabilidades.marcadorAi && (
            <article className="match-summary-score-ia">
              <span>
                {t(`${SUMMARY_TRANSLATION_PREFIX}.mostProbableScoreTagAi`)}
              </span>
              <strong>{resumenProbabilidades.marcadorAi.marcador}</strong>
              <small>
                {t(`${SUMMARY_TRANSLATION_PREFIX}.probabilityPercentage`, {
                  percentage: porcentaje(
                    resumenProbabilidades.marcadorAi.probabilidad,
                  ).toFixed(1),
                })}
              </small>
            </article>
          )}
        </section>
      )}

      <aside className="match-summary-disclaimer">
        <span aria-hidden="true">i</span>
        <p>
          <strong>{t(`${SUMMARY_TRANSLATION_PREFIX}.disclaimerTitle`)}</strong>{" "}
          {t(`${SUMMARY_TRANSLATION_PREFIX}.disclaimerText`)}
        </p>
      </aside>
    </div>
  );
}
