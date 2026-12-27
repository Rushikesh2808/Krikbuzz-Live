import { useState } from "react";
import { UserRound, LogOut, MessageCircle, Sparkles } from "lucide-react";
import useLiveMatch from "./useLiveMatch";
import useAuth from "./useAuth";
import Layout from "./components/Layout";
import AuthModal from "./components/AuthModal";
import Predictions from "./components/Predictions";
import {
  Scoreboard, Commentary, DetailedScorecard, Leaderboard, Highlights
} from "./components/MatchView";
import "./App.css";
import "./theme.css";
import FanChat from "./components/FanChat";
import AskMatch from "./components/AskMatch";

function App() {
  const [page, setPage] = useState("live");
  const [authOpen, setAuthOpen] = useState(false);
  const live = useLiveMatch(page === "scorecard");
  const auth = useAuth();

  function changePage(nextPage) {
    setPage(nextPage);
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  const titles = {
    live: "Live match centre",
    scorecard: "Match scorecard",
    predictions: "Predict & compete",
    chat: "Fan community",
    ask: "Ask the Match",
    highlights: "Innings highlights"
  };

  const account = auth.loading ? (
    <span className="subtle">Loading...</span>
  ) : auth.user ? (
    <div className="account-profile">
      <div className="account-avatar">
        {auth.user.name.charAt(0).toUpperCase()}
      </div>
      <div className="account-details">
        <strong>{auth.user.name}</strong>
      </div>
      <button className="icon-button" onClick={auth.logout} aria-label="Log out" title="Log out">
        <LogOut size={18} />
      </button>
    </div>
  ) : (
    <button className="primary-btn login-btn" onClick={() => setAuthOpen(true)}>
      <UserRound size={17} /> Log in
    </button>
  );

  const predictionProps = {
    match: live.match,
    token: auth.token,
    leaderboard: live.leaderboard,
    status: live.status,
    onLogin: () => setAuthOpen(true)
  };

  return (
    <Layout page={page} onPage={changePage} status={live.status}
      account={account} token={auth.token}>
      <div className="page-heading">
        <div>
          <h1>{titles[page]}</h1>
          <p>India vs Australia · T20 simulation</p>
        </div>
      </div>

      {live.error && <div className="notice" role="alert">{live.error}</div>}

      {live.status === "reconnecting" && live.match && (
        <div className="notice" role="status">
          Reconnecting to the live match...
        </div>
      )}

      {page === "live" && (
        <div className="dashboard-grid live-dashboard">
          <div className="stack">
            <div className="live-score">
              <Scoreboard match={live.match} balls={live.balls} card={live.card} status={live.status} />

              <div className="quick-actions">
                <button className="quick-action" onClick={() => changePage("chat")}>
                  <MessageCircle size={22} />
                  <div>
                    <strong>Fan chat</strong>
                    <small>Join the conversation</small>
                  </div>
                </button>

                <button className="quick-action ai-action" onClick={() => changePage("ask")}>
                  <Sparkles size={22} />
                  <div>
                    <strong>Ask the Match</strong>
                    <small>Explore match statistics</small>
                  </div>
                </button>
              </div>
            </div>
            <div className="live-commentary">
              <Commentary balls={live.balls} cycle={live.match?.score.cycle} />
            </div>
          </div>

          <div className="stack">
            <div className="live-predict"><Predictions {...predictionProps} /></div>
            <div className="live-leaderboard">
              <Leaderboard entries={live.leaderboard} compact />
            </div>
            <div className="live-highlights">
              <Highlights summaries={live.summaries} compact />
            </div>
          </div>
        </div>
      )}

      {page === "scorecard" && (
        <div className="stack">
          <Scoreboard match={live.match} balls={live.balls} card={live.card} status={live.status} />
          <DetailedScorecard card={live.card} />
        </div>
      )}

      {page === "predictions" && (
        <div className="dashboard-grid">
          <Predictions {...predictionProps} showHistory />
          <div className="stack">
            <Leaderboard entries={live.leaderboard} />
          </div>
        </div>
      )}

      {page === "chat" && (
        <div className="interaction-page chat-page">
          <FanChat
            messages={live.messages}
            user={auth.user}
            token={auth.token}
            status={live.status}
            onLogin={() => setAuthOpen(true)}
            addMessage={live.addMessage} />
        </div>
      )}

      {page === "ask" && (
        <div className="interaction-page ask-page">
          <AskMatch currentSeq={live.match?.seq} />
        </div>
      )}

      {page === "highlights" && (
        <div className="interaction-page">
          <Highlights summaries={live.summaries} />
        </div>
      )}

      {authOpen && (
        <AuthModal onClose={() => setAuthOpen(false)} onSuccess={auth.authenticate} />
      )}
    </Layout>
  );
}

export default App;