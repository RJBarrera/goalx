// hooks/useMatchSummary.js
import { useMemo } from "react";
import { useTranslation } from "react-i18next";

const normalizeProbability = (value) => {
  if (
    value === null ||
    value === undefined ||
    (typeof value === "string" && value.trim() === "")
  ) {
    return null;
  }

  const probability = Number(value);
  return Number.isFinite(probability) && probability >= 0 && probability <= 1
    ? probability
    : null;
};

export default function useMatchSummary(resultado, datosResultado) {
  const { t } = useTranslation();

  return useMemo(() => {
    if (!resultado || !datosResultado) return null;

    const { goles = {}, corners = {}, tarjetas = {} } = datosResultado;
    const { local, visitante, arbitro } = resultado.partido;

    // Validacion de registros
    const tieneCorners = ["Over 9.5", "Under 9.5"].some(
      (line) =>
        normalizeProbability(corners?.[line]) !== null ||
        normalizeProbability(corners?.xgboost?.[line]) !== null,
    );

    const tieneTarjetas =
      normalizeProbability(tarjetas?.["Over 4.5"]) !== null ||
      normalizeProbability(tarjetas?.["Under 4.5"]) !== null ||
      normalizeProbability(tarjetas?.xgboost_over_4_5) !== null ||
      normalizeProbability(tarjetas?.xgboost_under_4_5) !== null;

    const mercados = [];

    // Alinear cada resultado por modelo para comparar el mismo evento.
    const evaluarMercado = (
      categoria,
      opciones,
      descripcion,
      opcionesAi = [],
      config = {},
    ) => {
      const probabilitiesBySelection = (items) =>
        new Map(
          items.map((item) => [
            item.seleccion,
            normalizeProbability(item.probabilidad),
          ]),
        );
      const clasico = probabilitiesBySelection(opciones);
      const ia = probabilitiesBySelection(opcionesAi);
      const selections = new Set([...clasico.keys(), ...ia.keys()]);
      const outcomes = [...selections]
        .map((seleccion) => ({
          seleccion,
          clasico: clasico.get(seleccion) ?? null,
          ia: ia.get(seleccion) ?? null,
        }))
        .filter((outcome) => outcome.clasico !== null || outcome.ia !== null);

      if (outcomes.length > 0) {
        mercados.push({ categoria, descripcion, outcomes, ...config });
      }
    };

    // 1X2
    evaluarMercado(
      t("matchAnalytics.analytics.results.summaryKeys.matchResult"),
      [
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.teamWins",
            { team: local },
          ),
          probabilidad: goles?.["1X2"]?.Home,
          tipo: "resultado",
        },
        {
          seleccion: t("matchAnalytics.analytics.results.summaryKeys.draw"),
          probabilidad: goles?.["1X2"]?.Draw,
          tipo: "resultado",
        },
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.teamWins",
            { team: visitante },
          ),
          probabilidad: goles?.["1X2"]?.Away,
          tipo: "resultado",
        },
      ],
      t("matchAnalytics.analytics.results.summaryKeys.finalMatchResultDesc"),
      [
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.teamWins",
            { team: local },
          ),
          probabilidad: goles?.xgboost_1X2?.Home,
        },
        {
          seleccion: t("matchAnalytics.analytics.results.summaryKeys.draw"),
          probabilidad: goles?.xgboost_1X2?.Draw,
        },
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.teamWins",
            { team: visitante },
          ),
          probabilidad: goles?.xgboost_1X2?.Away,
        },
      ],
      { wide: true },
    );

    // LÍNEAS DE GOLES
    evaluarMercado(
      t("matchAnalytics.analytics.results.summaryKeys.goalsMarketTitle"),
      [
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.overGoals",
            { count: "1.5" },
          ),
          probabilidad: goles?.Over_Under?.["Over 1.5"],
        },
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.underGoals",
            { count: "1.5" },
          ),
          probabilidad: goles?.Over_Under?.["Under 1.5"],
        },
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.overGoals",
            { count: "2.5" },
          ),
          probabilidad: goles?.Over_Under?.["Over 2.5"],
        },
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.underGoals",
            { count: "2.5" },
          ),
          probabilidad: goles?.Over_Under?.["Under 2.5"],
        },
      ],
      t("matchAnalytics.analytics.results.summaryKeys.goalsLinesDesc"),
      [
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.overGoals",
            { count: "1.5" },
          ),
          probabilidad: goles?.xgboost_mercados?.["Over 1.5"],
        },
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.underGoals",
            { count: "1.5" },
          ),
          probabilidad: goles?.xgboost_mercados?.["Under 1.5"],
        },
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.overGoals",
            { count: "2.5" },
          ),
          probabilidad: goles?.xgboost_mercados?.["Over 2.5"],
        },
        {
          seleccion: t(
            "matchAnalytics.analytics.results.summaryKeys.underGoals",
            { count: "2.5" },
          ),
          probabilidad: goles?.xgboost_mercados?.["Under 2.5"],
        },
      ],
    );

    // BTTS
    evaluarMercado(
      t("matchAnalytics.analytics.results.summaryKeys.btts"),
      [
        {
          seleccion: t("matchAnalytics.analytics.results.summaryKeys.bttsYes"),
          probabilidad: goles?.BTTS?.Yes,
          tipo: "goles",
        },
        {
          seleccion: t("matchAnalytics.analytics.results.summaryKeys.bttsNo"),
          probabilidad: goles?.BTTS?.No,
          tipo: "goles",
        },
      ],
      t("matchAnalytics.analytics.results.summaryKeys.bttsMarketDesc"),
      [
        {
          seleccion: t("matchAnalytics.analytics.results.summaryKeys.bttsYes"),
          probabilidad: goles?.xgboost_mercados?.BTTS_Yes,
        },
        {
          seleccion: t("matchAnalytics.analytics.results.summaryKeys.bttsNo"),
          probabilidad: goles?.xgboost_mercados?.BTTS_No,
        },
      ],
    );

    // CÓRNERS TOTALES
    if (tieneCorners) {
      evaluarMercado(
        t("matchAnalytics.analytics.results.summaryKeys.corners"),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.overCorners",
              { count: "9.5" },
            ),
            probabilidad: corners?.["Over 9.5"],
            tipo: "corners",
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.underCorners",
              { count: "9.5" },
            ),
            probabilidad: corners?.["Under 9.5"],
            tipo: "corners",
          },
        ],
        t("matchAnalytics.analytics.results.summaryKeys.cornersMarketDesc"),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.overCorners",
              { count: "9.5" },
            ),
            probabilidad: corners?.xgboost?.["Over 9.5"],
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.underCorners",
              { count: "9.5" },
            ),
            probabilidad: corners?.xgboost?.["Under 9.5"],
          },
        ],
      );

      // CÓRNERS PRIMERA MITAD
      evaluarMercado(
        t("matchAnalytics.analytics.results.summaryKeys.corners1T"),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.overCorners",
              { count: "4.5" },
            ),
            probabilidad: corners?.["Over 4.5 1H"],
            tipo: "corners",
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.underCorners",
              { count: "4.5" },
            ),
            probabilidad: corners?.["Under 4.5 1H"],
            tipo: "corners",
          },
        ],
        t("matchAnalytics.analytics.results.summaryKeys.cornersMarketDesc1T"),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.overCorners",
              { count: "4.5" },
            ),
            probabilidad: corners?.xgboost?.["Over 4.5 1H"],
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.underCorners",
              { count: "4.5" },
            ),
            probabilidad: corners?.xgboost?.["Under 4.5 1H"],
          },
        ],
      );

      // CÓRNERS LOCAL 4.5
      evaluarMercado(
        t("matchAnalytics.analytics.results.summaryKeys.teamCornersTitle", {
          team: local,
        }),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamOverCorners",
              { team: local, count: "4.5" },
            ),
            probabilidad: corners?.["Home_Over_4.5"],
            tipo: "corners",
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamUnderCorners",
              { team: local, count: "4.5" },
            ),
            probabilidad: corners?.["Home_Under_4.5"],
            tipo: "corners",
          },
        ],
        t(
          "matchAnalytics.analytics.results.summaryKeys.homeIndividualMarketDesc",
        ),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamOverCorners",
              { team: local, count: "4.5" },
            ),
            probabilidad: corners?.xgboost?.["Home_Over_4.5"],
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamUnderCorners",
              { team: local, count: "4.5" },
            ),
            probabilidad: corners?.xgboost?.["Home_Under_4.5"],
          },
        ],
      );

      // CÓRNERS LOCAL 5.5
      evaluarMercado(
        t("matchAnalytics.analytics.results.summaryKeys.teamLineTitle", {
          team: local,
          count: "5.5",
        }),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamOverCorners",
              { team: local, count: "5.5" },
            ),
            probabilidad: corners?.["Home_Over_5.5"],
            tipo: "corners",
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamUnderCorners",
              { team: local, count: "5.5" },
            ),
            probabilidad: corners?.["Home_Under_5.5"],
            tipo: "corners",
          },
        ],
        t(
          "matchAnalytics.analytics.results.summaryKeys.homeIndividualMarketDesc",
        ),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamOverCorners",
              { team: local, count: "5.5" },
            ),
            probabilidad: corners?.xgboost?.["Home_Over_5.5"],
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamUnderCorners",
              { team: local, count: "5.5" },
            ),
            probabilidad: corners?.xgboost?.["Home_Under_5.5"],
          },
        ],
      );

      // CÓRNERS VISITANTE 3.5
      evaluarMercado(
        t("matchAnalytics.analytics.results.summaryKeys.teamCornersTitle", {
          team: visitante,
        }),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamOverCorners",
              { team: visitante, count: "3.5" },
            ),
            probabilidad: corners?.["Away_Over_3.5"],
            tipo: "corners",
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamUnderCorners",
              { team: visitante, count: "3.5" },
            ),
            probabilidad: corners?.["Away_Under_3.5"],
            tipo: "corners",
          },
        ],
        t(
          "matchAnalytics.analytics.results.summaryKeys.awayIndividualMarketDesc",
        ),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamOverCorners",
              { team: visitante, count: "3.5" },
            ),
            probabilidad: corners?.xgboost?.["Away_Over_3.5"],
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamUnderCorners",
              { team: visitante, count: "3.5" },
            ),
            probabilidad: corners?.xgboost?.["Away_Under_3.5"],
          },
        ],
      );

      // CÓRNERS VISITANTE 4.5
      evaluarMercado(
        t("matchAnalytics.analytics.results.summaryKeys.teamLineTitle", {
          team: visitante,
          count: "4.5",
        }),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamOverCorners",
              { team: visitante, count: "4.5" },
            ),
            probabilidad: corners?.["Away_Over_4.5"],
            tipo: "corners",
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamUnderCorners",
              { team: visitante, count: "4.5" },
            ),
            probabilidad: corners?.["Away_Under_4.5"],
            tipo: "corners",
          },
        ],
        t(
          "matchAnalytics.analytics.results.summaryKeys.awayIndividualMarketDesc",
        ),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamOverCorners",
              { team: visitante, count: "4.5" },
            ),
            probabilidad: corners?.xgboost?.["Away_Over_4.5"],
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.teamUnderCorners",
              { team: visitante, count: "4.5" },
            ),
            probabilidad: corners?.xgboost?.["Away_Under_4.5"],
          },
        ],
      );
    }

    // TARJETAS
    if (tieneTarjetas) {
      const refereeName =
        arbitro?.toLowerCase() === "desconocido"
          ? t("sportsSelect.unknownReferee")
          : arbitro;

      evaluarMercado(
        t("matchAnalytics.analytics.results.summaryKeys.cards"),
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.overCards",
              { count: "4.5" },
            ),
            probabilidad: tarjetas?.["Over 4.5"],
            tipo: "tarjetas",
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.underCards",
              { count: "4.5" },
            ),
            probabilidad: tarjetas?.["Under 4.5"],
            tipo: "tarjetas",
          },
        ],
        "",
        [
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.overCards",
              { count: "4.5" },
            ),
            probabilidad: tarjetas?.xgboost_over_4_5,
          },
          {
            seleccion: t(
              "matchAnalytics.analytics.results.summaryKeys.underCards",
              { count: "4.5" },
            ),
            probabilidad: tarjetas?.xgboost_under_4_5,
          },
        ],
        {
          notas: {
            clasico: t(
              "matchAnalytics.analytics.results.summaryKeys.refereeAdjustedDesc",
              { referee: refereeName },
            ),
          },
        },
      );
    }

    const primaryMarketLabels = new Set([
      t("matchAnalytics.analytics.results.summaryKeys.matchResult"),
      t("matchAnalytics.analytics.results.summaryKeys.goalsMarketTitle"),
      t("matchAnalytics.analytics.results.summaryKeys.btts"),
      t("matchAnalytics.analytics.results.summaryKeys.corners"),
      t("matchAnalytics.analytics.results.summaryKeys.cards"),
    ]);
    const mercadosPrincipales = mercados.filter((market) =>
      primaryMarketLabels.has(market.categoria),
    );
    const mercadosSecundarios = mercados.filter(
      (market) => !primaryMarketLabels.has(market.categoria),
    );

    const elegirMejorResultado = (market, model) =>
      market.outcomes.reduce((best, outcome) => {
        if (outcome[model] === null) return best;
        return best === null || outcome[model] > best[model] ? outcome : best;
      }, null);

    const mejoresPorMercado = mercados.map((market) => ({
      market,
      clasico: elegirMejorResultado(market, "clasico"),
      ia: elegirMejorResultado(market, "ia"),
    }));

    const consensusKey = (categoria, seleccion) => `${categoria}::${seleccion}`;
    const consensusPicks = mejoresPorMercado
      .filter(
        ({ clasico, ia }) =>
          clasico && ia && clasico.seleccion === ia.seleccion,
      )
      .map(({ market, clasico, ia }) => ({
        key: consensusKey(market.categoria, clasico.seleccion),
        categoria: market.categoria,
        seleccion: clasico.seleccion,
        clasico: clasico.clasico,
        ia: ia.ia,
        tipo: "consensus",
      }))
      .sort((a, b) => Math.min(b.clasico, b.ia) - Math.min(a.clasico, a.ia));

    const destacados = consensusPicks.slice(0, 6);
    const selectedKeys = new Set(destacados.map((pick) => pick.key));
    const fallbacks = {
      clasico: mejoresPorMercado
        .filter(({ clasico }) => clasico !== null)
        .map(({ market, clasico }) => ({
          key: consensusKey(market.categoria, clasico.seleccion),
          categoria: market.categoria,
          seleccion: clasico.seleccion,
          clasico: clasico.clasico,
          ia: clasico.ia,
          tipo: "clasico",
          rankingProbability: clasico.clasico,
        }))
        .filter((pick) => !selectedKeys.has(pick.key))
        .sort((a, b) => b.rankingProbability - a.rankingProbability),
      ia: mejoresPorMercado
        .filter(({ ia }) => ia !== null)
        .map(({ market, ia }) => ({
          key: consensusKey(market.categoria, ia.seleccion),
          categoria: market.categoria,
          seleccion: ia.seleccion,
          clasico: ia.clasico,
          ia: ia.ia,
          tipo: "ia",
          rankingProbability: ia.ia,
        }))
        .filter((pick) => !selectedKeys.has(pick.key))
        .sort((a, b) => b.rankingProbability - a.rankingProbability),
    };

    let nextModel =
      (fallbacks.clasico[0]?.rankingProbability ?? -1) >=
      (fallbacks.ia[0]?.rankingProbability ?? -1)
        ? "clasico"
        : "ia";

    while (destacados.length < 6) {
      let candidate = fallbacks[nextModel].find(
        (pick) => !selectedKeys.has(pick.key),
      );

      if (!candidate) {
        nextModel = nextModel === "clasico" ? "ia" : "clasico";
        candidate = fallbacks[nextModel].find(
          (pick) => !selectedKeys.has(pick.key),
        );
      }

      if (!candidate) break;

      selectedKeys.add(candidate.key);
      destacados.push(candidate);
      nextModel = nextModel === "clasico" ? "ia" : "clasico";
    }

    // MARCADOR EXACTO MÁS PROBABLE (Clasico)
    const marcador =
      Object.entries(goles?.Top_Scores || {})
        .map(([score, probability]) => ({
          marcador: score,
          probabilidad: normalizeProbability(probability),
        }))
        .filter((item) => item.probabilidad !== null)
        .sort((a, b) => b.probabilidad - a.probabilidad)[0] || null;

    // MARCADOR EXACTO MAS PROBABLE (XGBOOST IA)
    const marcadorAi =
      Object.entries(goles?.Top_Scores_AI || {})
        .map(([score, probability]) => ({
          marcador: score,
          probabilidad: normalizeProbability(probability),
        }))
        .filter((item) => item.probabilidad !== null)
        .sort((a, b) => b.probabilidad - a.probabilidad)[0] || null;

    // TENDENCIAS (Mantenemos las clasicas y sumamos las de IA)
    const totalXg =
      Number(goles?.expected_goals_home || 0) +
      Number(goles?.expected_goals_away || 0);
    const totalCorners = Number(corners?.expected_total || 0);
    const totalCards = Number(tarjetas?.expected_total || 0);

    // Variables de IA
    const totalXgAi =
      Number(goles?.xgboost_expected_goals_home || 0) +
      Number(goles?.xgboost_expected_goals_away || 0);
    const probBttsAi = Number(goles?.xgboost_mercados?.BTTS_Yes || 0);
    const probOver95CornersAi = Number(corners?.xgboost?.["Over 9.5"] || 0);

    const tendencias = [];

    // Tendencias Clasicas
    if (totalXg >= 2.8)
      tendencias.push(
        t(
          "matchAnalytics.analytics.results.summaryKeys.trends.highOffensiveProduction",
          { value: "2.8" },
        ),
      );
    if (totalXg <= 2.1)
      tendencias.push(
        t(
          "matchAnalytics.analytics.results.summaryKeys.trends.lowOffensiveProduction",
          { value: "2.1" },
        ),
      );
    if (tieneCorners && totalCorners >= 9.5)
      tendencias.push(
        t(
          "matchAnalytics.analytics.results.summaryKeys.trends.highCornersExpectation",
          { value: "9.5" },
        ),
      );
    if (tieneTarjetas && totalCards >= 4.5)
      tendencias.push(
        t(
          "matchAnalytics.analytics.results.summaryKeys.trends.highCardsExpectation",
          { value: "4.5" },
        ),
      );

    // Tendencias (IA)
    if (totalXgAi >= 2.8) {
      tendencias.push(
        t(
          "matchAnalytics.analytics.results.summaryKeys.trends.highOffensiveProductionAi",
        ),
      );
    } else if (totalXgAi <= 2.0 && totalXgAi > 0) {
      tendencias.push(
        t(
          "matchAnalytics.analytics.results.summaryKeys.trends.lowOffensiveProductionAi",
        ),
      );
    }

    if (probBttsAi >= 0.6) {
      tendencias.push(
        t("matchAnalytics.analytics.results.summaryKeys.trends.highBttsAi"),
      );
    }

    if (tieneCorners && probOver95CornersAi >= 0.6) {
      tendencias.push(
        t(
          "matchAnalytics.analytics.results.summaryKeys.trends.highCornersExpectationAi",
        ),
      );
    }

    return {
      destacados: destacados.map(
        ({ categoria, seleccion, clasico, ia, tipo }) => ({
          categoria,
          seleccion,
          clasico,
          ia,
          tipo,
        }),
      ),
      mercadosPrincipales,
      mercadosSecundarios,
      marcador,
      marcadorAi,
      tendencias,
    };
  }, [resultado, datosResultado, t]);
}
