import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faEye, faFloppyDisk, faFutbol, faRotateLeft } from "@fortawesome/free-solid-svg-icons";
import MatchFields from "./MatchFields";
import MatchPreview from "./MatchPreview";
import { deriveMatchValues } from "./matchDerived";
import { prepareMatchValues, validateMatch } from "./matchValidation";

function MatchEditor({ fields, derivedFields, teams, onSave, saving }) {
  const { t } = useTranslation();
  const [values, setValues] = useState({});
  const [preview, setPreview] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);
  const [refreshPending, setRefreshPending] = useState(false);
  const [refreshMarkerFailed, setRefreshMarkerFailed] = useState(false);
  const previewRef = useRef(null);
  const sendingRef = useRef(false);
  const derivedValues = deriveMatchValues(values);

  useEffect(() => {
    if (preview) previewRef.current?.focus();
  }, [preview]);

  const change = (name, value) => {
    setValues((current) => ({ ...current, [name]: value }));
    setPreview(false);
    setError("");
    setSuccess(false);
    setRefreshPending(false);
    setRefreshMarkerFailed(false);
  };

  const clear = () => {
    setValues({});
    setPreview(false);
    setError("");
    setSuccess(false);
    setRefreshPending(false);
    setRefreshMarkerFailed(false);
  };

  const showPreview = (event) => {
    event.preventDefault();
    const validationError = validateMatch(fields, values, teams);
    setError(validationError);
    setSuccess(false);
    setPreview(!validationError);
  };

  const save = async () => {
    if (sendingRef.current) return;
    const validationError = validateMatch(fields, values, teams);
    if (validationError) {
      setError(validationError);
      setPreview(false);
      return;
    }
    sendingRef.current = true;
    try {
      const result = await onSave(prepareMatchValues(fields, values));
      if (result?.error) {
        setError(result.error);
      } else if (result?.saved) {
        setValues({});
        setPreview(false);
        setError("");
        setSuccess(true);
        setRefreshPending(Boolean(result.refreshPending));
        setRefreshMarkerFailed(Boolean(result.refreshMarkerFailed));
      }
    } finally {
      sendingRef.current = false;
    }
  };

  return (
    <form className="admin-matches__card" onSubmit={showPreview} noValidate>
      <div className={`admin-matches__layout${preview ? " admin-matches__layout--preview" : ""}`}>
        <div className="admin-matches__editor">
          <h2><FontAwesomeIcon icon={faFutbol} aria-hidden="true" /> {t("adminMatches.formTitle")}</h2>
          <p className="admin-matches__hint">{t("adminMatches.formHint")}</p>
          <fieldset disabled={saving} className="admin-matches__fieldset">
            <MatchFields fields={fields} values={values} teams={teams} onChange={change} />
          </fieldset>
          {error && <p className="admin-matches__notice admin-matches__notice--error" role="alert">{t(`adminMatches.${error}`)}</p>}
          {success && <p className="admin-matches__notice admin-matches__notice--success" role="status">{t("adminMatches.saved")}</p>}
          {success && refreshPending && <p className="admin-matches__notice" role="status">{t("adminMatches.refreshPending")}</p>}
          {success && refreshMarkerFailed && <p className="admin-matches__notice admin-matches__notice--error" role="alert">{t("adminMatches.refreshMarkerFailed")}</p>}
          <div className="admin-matches__actions">
            <button type="button" className="admin-matches__button" disabled={saving} onClick={clear}><FontAwesomeIcon icon={faRotateLeft} aria-hidden="true" /> {t("adminMatches.clear")}</button>
            {!preview ? (
              <button type="submit" className="admin-matches__button admin-matches__button--primary" disabled={saving}><FontAwesomeIcon icon={faEye} aria-hidden="true" /> {t("adminMatches.preview")}</button>
            ) : (
              <>
                <button type="button" className="admin-matches__button" disabled={saving} onClick={() => setPreview(false)}>{t("adminMatches.edit")}</button>
                <button type="button" className="admin-matches__button admin-matches__button--primary" disabled={saving} onClick={save}>
                  <FontAwesomeIcon icon={faFloppyDisk} aria-hidden="true" />{" "}
                  {saving ? t("adminMatches.saving") : t("adminMatches.save")}
                </button>
              </>
            )}
          </div>
        </div>
        {preview && (
          <section className="admin-matches__review" aria-labelledby="admin-matches-preview">
            <h2 id="admin-matches-preview" ref={previewRef} tabIndex={-1}>{t("adminMatches.preview")}</h2>
            <p className="admin-matches__hint">{t("adminMatches.previewHint")}</p>
            <MatchPreview fields={[...fields, ...derivedFields]} values={{ ...values, ...derivedValues }} />
          </section>
        )}
      </div>
    </form>
  );
}

export default MatchEditor;
