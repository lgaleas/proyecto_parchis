// frontend/src/components/Informes/Section.jsx
import Icon from '../Icon/Icon';

const Section = ({ icon, title, children }) => (
    <section className="report-section">
        <h2 className="section-title"><Icon name={icon} size={20} />{title}</h2>
        {children}
    </section>
);

export default Section;