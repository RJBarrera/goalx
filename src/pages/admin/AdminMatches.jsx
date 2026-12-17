import axios from "axios";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faShieldHalved } from "@fortawesome/free-solid-svg-icons";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../context/AuthContext";
import { useCompetition } from "../../context/CompetitionContext";
import MatchEditor from "./MatchEditor";
import { normalizeMatchForm } from "./matchFormContract";
import "./AdminMatches.css";

function MatchForm({ competitionId, onSavingChange }) {
  const { t } = useTranslation();
  const { clearSession } = useAuth();
  const [form, setForm] = useState(null);
  const [status, setStatus] = useState("loading");
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);
  const mounted = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    mounted.current = true;
    axios.get("/api/admin/matches/form", {
      params: { competition: competitionId },
      withCredentials: true,
      signal: controller.signal,
    }).then(({ data }) => {
      const nextForm = normalizeMatchForm(data, competitionId);
      if (!controller.signal.aborted) {
        setForm(nextForm);
        setStatus("ready");
      }
    }).catch((error) => {
      if (controller.signal.aborted) return;
      if (error?.response?.status === 401) {
        clearSession();
        return;
      }
      setStatus("error");
    });
    return () => {
      mounted.current = false;
      controller.abort();
    };
  }, [competitionId, attempt, clearSession]);

  const save = async (values) => {
    setSaving(true);
    onSavingChange(true);
    try {
      const { data } = await axios.post("/api/admin/matches", values, {
        params: { competition: competitionId },
        withCredentials: true,
      });
      if (!data || data.success !== true) return { error: "saveError" };
      return {
        saved: true,
        refreshPending: data.refresh_pending === true,
        refreshMarkerFailed: data.refresh_marker_saved === false,
      };
    } catch (error) {
      if (error?.response?.status === 401) {
        clearSession();
        return {};
      }
      if (error?.response?.status === 409) return { error: "duplicate" };
      if (error?.response?.status === 503) return { error: "unavailable" };
      if (error?.response?.status === 422) return { error: "invalidForm" };
      return { error: "saveError" };
    } finally {
      if (mounted.current) {
        setSaving(false);
        onSavingChange(false);
      }
    }
  };

  if (status === "loading") return <div className="admin-matches__notice" role="status">{t("adminMatches.loadingForm")}</div>;
  if (status === "error") return (
    <div className="admin-matches__card">
      <div className="admin-matches__notice admin-matches__notice--error" role="alert">{t("adminMatches.formError")}</div>
      <div className="admin-matches__actions">
        <button type="button" className="admin-matches__button" onClick={() => { setStatus("loading"); setAttempt((value) => value + 1); }}>{t("adminMatches.retry")}</button>
      </div>
    </div>
  );
  if (form.teams.length < 2) return <div className="admin-matches__notice" role="status">{t("adminMatches.noTeams")}</div>;
  return <MatchEditor fields={form.fields} derivedFields={form.derivedFields} teams={form.teams} onSave={save} saving={saving} />;
}

function AdminMatches() {
  const { t, i18n } = useTranslation();
  const {
    competitions,
    competitionId,
    loading,
    error,
    refreshCompetitions,
  } = useCompetition();
  const [selectedCompetition, setSelectedCompetition] = useState(null);
  const [saving, setSaving] = useState(false);
  const activeCompetition = competitions.some((item) => item.id === selectedCompetition)
    ? selectedCompetition
    : competitionId;

  return (
    <main className="admin-matches">
      <header className="admin-matches__header">
        <div className="admin-matches__header-inner">
          <div>
            <span className="admin-matches__eyebrow"><FontAwesomeIcon icon={faShieldHalved} aria-hidden="true" /> {t("adminMatches.eyebrow")}</span>
            <h1>{t("adminMatches.title")}</h1>
            <p>{t("adminMatches.subtitle")}</p>
          </div>
          <label className="admin-matches__language">
            <span>{t("adminMatches.language")}</span>
            <select value={i18n.resolvedLanguage || "en"} onChange={(event) => i18n.changeLanguage(event.target.value)}>
              <option value="es">Español</option>
              <option value="en">English</option>
              <option value="pt">Português</option>
              <option value="fr">Français</option>
              <option value="de">Deutsch</option>
              <option value="ru">Русский</option>
            </select>
          </label>
        </div>
      </header>
      <div className="admin-matches__content">
        <section className="admin-matches__card">
          <h2>{t("adminMatches.competitionTitle")}</h2>
          <p className="admin-matches__hint">{t("adminMatches.competitionHint")}</p>
          {loading ? (
            <div className="admin-matches__notice" role="status">{t("adminMatches.loadingCompetitions")}</div>
          ) : error ? (
            <>
              <div className="admin-matches__notice admin-matches__notice--error" role="alert">{t("adminMatches.competitionError")}</div>
              <div className="admin-matches__actions">
                <button className="admin-matches__button" type="button" onClick={refreshCompetitions}>{t("adminMatches.retry")}</button>
              </div>
            </>
          ) : competitions.length === 0 ? (
            <div className="admin-matches__notice">{t("adminMatches.noCompetitions")}</div>
          ) : (
            <label className="admin-matches__field">
              <span>{t("adminMatches.competition")}</span>
              <select value={activeCompetition} disabled={saving} onChange={(event) => setSelectedCompetition(event.target.value)}>
                {competitions.map((competition) => (
                  <option key={competition.id} value={competition.id}>{competition.name || competition.short_name || competition.id}</option>
                ))}
              </select>
            </label>
          )}
        </section>
        {!loading && !error && activeCompetition && (
          <MatchForm key={activeCompetition} competitionId={activeCompetition} onSavingChange={setSaving} />
        )}
      </div>
    </main>
  );
}

export default AdminMatches;
