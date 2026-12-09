// frontend/src/components/ui/Pager.jsx
import Icon from '../Icon/Icon';

const Pager = ({ page, pages, total, size, onPage }) => {
    if (pages <= 1) return null;
    const from = page * size + 1;
    const to = Math.min(total, (page + 1) * size);
    const atStart = page === 0;
    const atEnd = page === pages - 1;

    return (
        <nav className="pager" aria-label="Paginación">
            <span className="pager-status tabular">{from}–{to} de {total} · página {page + 1}/{pages}</span>
            <div className="pager-buttons">
                <button className="ghost" disabled={atStart} onClick={() => onPage(0)} aria-label="Primera página" title="Primera página">
                    <Icon name="skip-back" />
                </button>
                <button className="ghost" disabled={atStart} onClick={() => onPage(page - 1)} aria-label="Página anterior" title="Página anterior">
                    <Icon name="chevron-left" />
                </button>
                <button className="ghost" disabled={atEnd} onClick={() => onPage(page + 1)} aria-label="Página siguiente" title="Página siguiente">
                    <Icon name="chevron-right" />
                </button>
                <button className="ghost" disabled={atEnd} onClick={() => onPage(pages - 1)} aria-label="Última página" title="Última página">
                    <Icon name="skip-forward" />
                </button>
            </div>
        </nav>
    );
};

export default Pager;