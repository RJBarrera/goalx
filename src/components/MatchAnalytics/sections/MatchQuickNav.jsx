// sections/MatchQuickNav.jsx
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

export default function MatchQuickNav({
  items,
  onSelect,
  onToggleAll,
  isAllCollapsed,
}) {
  const { t } = useTranslation();
  const [activeId, setActiveId] = useState(items[0]?.id || "");
  const [indicatorStyle, setIndicatorStyle] = useState({
    left: 0,
    width: 0,
    opacity: 0,
  });

  const buttonsRef = useRef({});
  const isClickingRef = useRef(false);
  const clickTimeoutRef = useRef(null);
  const animationFrameRef = useRef(null);

  // Detectar la sección que cruza la línea de activación bajo el navbar.
  useEffect(() => {
    if (!items?.length) return undefined;

    const actualizarSeccionActiva = () => {
      animationFrameRef.current = null;
      if (isClickingRef.current) return;

      const activationLine = Math.min(140, window.innerHeight * 0.35);
      let activeItem = items[0];

      for (const item of items) {
        const element = document.getElementById(item.id);
        if (element && element.getBoundingClientRect().top <= activationLine) {
          activeItem = item;
        }
      }

      setActiveId(activeItem.id);
    };

    const programarActualizacion = () => {
      if (animationFrameRef.current !== null) return;
      animationFrameRef.current = window.requestAnimationFrame(
        actualizarSeccionActiva,
      );
    };

    const liberarSeleccionManual = () => {
      isClickingRef.current = false;
      if (clickTimeoutRef.current) {
        clearTimeout(clickTimeoutRef.current);
        clickTimeoutRef.current = null;
      }
      programarActualizacion();
    };

    const manejarScroll = () => {
      if (isClickingRef.current) {
        if (clickTimeoutRef.current) clearTimeout(clickTimeoutRef.current);
        clickTimeoutRef.current = setTimeout(liberarSeleccionManual, 180);
        return;
      }

      programarActualizacion();
    };

    const manejarIntencionDeScroll = () => {
      if (isClickingRef.current) liberarSeleccionManual();
    };

    const resizeObserver =
      typeof ResizeObserver === "undefined"
        ? null
        : new ResizeObserver(programarActualizacion);

    const results = document.querySelector(".match-results");
    if (results) resizeObserver?.observe(results);
    items.forEach((item) => {
      const element = document.getElementById(item.id);
      if (element) resizeObserver?.observe(element);
    });

    window.addEventListener("scroll", manejarScroll, { passive: true });
    window.addEventListener("resize", programarActualizacion);
    window.addEventListener("wheel", manejarIntencionDeScroll, {
      passive: true,
    });
    window.addEventListener("touchstart", manejarIntencionDeScroll, {
      passive: true,
    });
    document.addEventListener("scrollend", liberarSeleccionManual);
    programarActualizacion();

    return () => {
      window.removeEventListener("scroll", manejarScroll);
      window.removeEventListener("resize", programarActualizacion);
      window.removeEventListener("wheel", manejarIntencionDeScroll);
      window.removeEventListener("touchstart", manejarIntencionDeScroll);
      document.removeEventListener("scrollend", liberarSeleccionManual);
      resizeObserver?.disconnect();
      if (clickTimeoutRef.current) clearTimeout(clickTimeoutRef.current);
      if (animationFrameRef.current !== null) {
        window.cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [items]);

  // Posicionamiento de la pastilla deslizante sin mover la pista al hacer scroll.
  useLayoutEffect(() => {
    const botonActivo = buttonsRef.current[activeId];

    if (botonActivo) {
      setIndicatorStyle({
        left: botonActivo.offsetLeft,
        width: botonActivo.offsetWidth,
        opacity: 1,
      });
    }
  }, [activeId, items]);

  const handleClick = (item) => {
    isClickingRef.current = true;
    if (clickTimeoutRef.current) clearTimeout(clickTimeoutRef.current);

    // Margen para que empiece el scroll diferido por el componente padre.
    clickTimeoutRef.current = setTimeout(() => {
      isClickingRef.current = false;
      clickTimeoutRef.current = null;
    }, 500);

    setActiveId(item.id);
    onSelect(item);
  };

  if (!items || items.length === 0) return null;

  return (
    <div className="match-quick-nav-wrapper">
      <nav
        className="match-quick-nav"
        aria-label="Navegación de mercados y estadísticas"
      >
        {/* Pista de secciones */}
        <div className="match-quick-nav__track">
          <span
            className="match-quick-nav__indicator"
            style={{
              transform: `translateX(${indicatorStyle.left}px)`,
              width: `${indicatorStyle.width}px`,
              opacity: indicatorStyle.opacity,
            }}
            aria-hidden="true"
          />

          {items.map((item) => {
            const isActive = activeId === item.id;
            return (
              <button
                key={item.id}
                ref={(el) => (buttonsRef.current[item.id] = el)}
                type="button"
                className={`match-quick-nav__item ${isActive ? "is-active" : ""}`}
                onClick={() => handleClick(item)}
                aria-current={isActive ? "true" : undefined}
              >
                {item.code && (
                  <span
                    className={`match-quick-nav__code ${item.codeClass || ""}`}
                  >
                    {item.code}
                  </span>
                )}
                <span className="match-quick-nav__label">{item.label}</span>
              </button>
            );
          })}
        </div>

        {/* Botón de acción: Colapsar / Desplegar Todo */}
        {onToggleAll && (
          <>
            <span className="match-quick-nav__divider" aria-hidden="true" />
            <button
              type="button"
              className={`match-quick-nav__toggle-all ${isAllCollapsed ? "is-collapsed" : ""}`}
              onClick={onToggleAll}
              title={
                isAllCollapsed
                  ? t("matchAnalytics.analytics.results.quickNav.expandAll")
                  : t("matchAnalytics.analytics.results.quickNav.collapseAll")
              }
              aria-label={
                isAllCollapsed
                  ? t("matchAnalytics.analytics.results.quickNav.expandAll")
                  : t("matchAnalytics.analytics.results.quickNav.collapseAll")
              }
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                {isAllCollapsed ? (
                  // Icono para Expandir (flechas hacia afuera)
                  <>
                    <polyline points="7 11 12 6 17 11" />
                    <polyline points="7 17 12 22 17 17" />
                  </>
                ) : (
                  // Icono para Colapsar (flechas hacia adentro)
                  <>
                    <polyline points="7 6 12 11 17 6" />
                    <polyline points="7 22 12 17 17 22" />
                  </>
                )}
              </svg>
            </button>
          </>
        )}
      </nav>
    </div>
  );
}
