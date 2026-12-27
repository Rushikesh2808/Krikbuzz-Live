import {
    Activity, ClipboardList, Radio, Target,
    MessageCircle, Sparkles, Zap
} from 'lucide-react';

import WicketAlerts from "./WicketAlerts";

export default function Layout({ page, onPage, status, children, account, token }) {
    const navigation = [
        { id: "live", label: "Live", icon: Activity },
        { id: "scorecard", label: "Scorecard", icon: ClipboardList },
        { id: "predictions", label: "Predict", icon: Target },
        { id: "chat", label: "Chat", icon: MessageCircle },
        { id: "ask", label: "Ask", icon: Sparkles },
        { id: "highlights", label: "Highlights", icon: Zap }
    ];

    function renderNavigation(className) {
        return (
            <nav className={className} aria-label="Match navigation">
                {navigation.map(item => {
                    const Icon = item.icon;

                    return (
                        <button
                            key={item.id}
                            className={page === item.id ? 'active' : ''}
                            aria-current={page === item.id ? 'page' : undefined}
                            onClick={() => onPage(item.id)}
                        >
                            <Icon size={21} />
                            <span>{item.label}</span>
                        </button>
                    );
                })}
            </nav>
        );
    }

    return (
        <div className="app-shell">
            <a className="skip-link" href="#main-content">Skip to content</a>

            <aside className="sidebar">
                <button className="brand" onClick={() => onPage('live')}>
                    <span className="brand-icon">K</span>
                    <div>
                        <strong>Krikbuzz <span>LIVE</span></strong>
                        <small>Match centre</small>
                    </div>
                </button>

                {renderNavigation('side-nav')}

                <div className="sidebar-footer">
                    <Radio size={20} />
                    <div>
                        <strong>Always-live demo</strong>
                        <small>Simulated T20 cricket</small>
                    </div>
                </div>
            </aside>

            <div className="content-shell">
                <header className="topbar">
                    <button
                        className="brand mobile-brand"
                        onClick={() => onPage('live')}
                    >
                        <span className="brand-icon">K</span>
                        <strong>Krikbuzz <span>LIVE</span></strong>
                    </button>

                    <div className="breadcrumb">
                        Cricket / <strong>
                            {{
                                live: "Live match",
                                scorecard: "Scorecard",
                                predictions: "Predictions & rankings",
                                chat: "Fan chat",
                                ask: "Ask the Match",
                                highlights: "Innings highlights"
                            }[page]}
                        </strong>
                    </div>

                    <div className="header-actions">
                        <div className={`connection ${status}`} role="status">
                            <span className="status-dot" />
                            {status === 'live'
                                ? 'Connected'
                                : status === 'connecting' ? 'Connecting' : 'Reconnecting'}
                        </div>

                        <WicketAlerts token={token} />
                        {account}
                    </div>
                </header>

                <main id="main-content" className="main-content">
                    {children}
                    <footer>
                        Krikbuzz Live · Simulated cricket data
                    </footer>
                </main>
            </div>

            {renderNavigation('mobile-nav')}
        </div>
    );
}
