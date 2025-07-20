import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import Home from "../../assets/home.png";
import HomeActive from "../../assets/home-active.png";
import Chat from "../../assets/chat.png";
import ChatActive from "../../assets/chat-active.png";
import ReviewIcon from "../../assets/review.png";
import ReviewActive from "../../assets/review-active.png";
import DraftIcon from "../../assets/draft.png";
import DraftActive from "../../assets/draft-active.png";
import MailIcon from "../../assets/mail.png";
import MailActive from "../../assets/mail-active.png";
import History from "../../assets/history.png";
import HistoryActive from "../../assets/history.png";
import Updates from "../../assets/updates.png";
import UpdatesActive from "../../assets/updates.png";
import CaseIcon from "../../assets/case.png";
import CaseActive from "../../assets/case-active.png";

import './IconSidebar.css';

const useTabSync = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = React.useState('home');

  React.useEffect(() => {
    const pathToTab = {
      '/': 'home',
      '/contract': 'contract',
      '/contract/:id': 'contract',
      '/review/new': 'review',
      '/review/history/:id': 'review',
      '/chat': 'chat',
      '/chat/:id': 'chat',
      '/case': 'case',
      '/case/:id': 'case',
      '/emails': 'emails',
      '/history': 'history',
      '/updates': 'updates',
    };

    let tab = 'home';
    Object.keys(pathToTab).forEach((path) => {
      if (path.includes(':id')) {
        const regex = new RegExp(`^${path.replace(':id', '[^/]+')}$`);
        if (regex.test(location.pathname)) {
          tab = pathToTab[path];
        }
      } else if (location.pathname === path) {
        tab = pathToTab[path];
      }
    });

    setActiveTab(tab);
  }, [location.pathname]);

  const setTab = (tab) => {
    const pathMap = {
      home: '/',
      contract: '/contract',
      review: '/review/new',
      chat: '/chat',
      case: '/case',
      emails: '/emails',
      history: '/history',
      updates: '/updates',
    };
    const path = pathMap[tab] || '/';
    setActiveTab(tab);
    navigate(path);
  };

  return [activeTab, setTab];
};

const IconSideBar = ({ toggleSidebar, currentComponent  }) => {
  const isWhiteBg = currentComponent === 'case' || currentComponent === 'chat';
  const [activeTab, setActiveTab] = useTabSync();

  const iconMap = {
    home: { inactive: Home, active: HomeActive },
    case: { inactive: CaseIcon, active: CaseActive },
    chat: { inactive: Chat, active: ChatActive },
    contract: { inactive: DraftIcon, active: DraftActive },
    review: { inactive: ReviewIcon, active: ReviewActive },
    history: { inactive: History, active: HistoryActive },
    updates: { inactive: Updates, active: UpdatesActive },
    emails: { inactive: MailIcon, active: MailActive },
  };

  const handleChatClick = () => {
    setActiveTab('chat');
    if (toggleSidebar) {
      toggleSidebar();
    }
  };

  return (
    <div className="icon-sidebar">
      <button
        onClick={() => setActiveTab('home')}
        className={`icon-tab ${activeTab === 'home' ? 'active' : ''}`}
        style={{ backgroundColor: isWhiteBg ? '#ffffff' : '#f6f8fa' }}
        title="Home"
      >
        <img
          src={activeTab === 'home' ? iconMap['home'].active : iconMap['home'].inactive}
          width="23"
          height="23"
          className="home-icon"
          alt="Home Icon"
        />
      </button>
      <button
        onClick={handleChatClick}
        className={`icon-tab ${activeTab === 'chat' ? 'active' : ''}`}
        title="Chat"
      >
        <img
          src={activeTab === 'chat' ? iconMap['chat'].active : iconMap['chat'].inactive}
          width="24"
          height="24"
          className="chat-icon"
          alt="Chat Icon"
        />
      </button>
      <button
        onClick={() => setActiveTab('case')}
        className={`icon-tab ${activeTab === 'case' ? 'active' : ''}`}
        title="Case"
      >
        <img
          src={activeTab === 'case' ? iconMap['case'].active : iconMap['case'].inactive}
          width="25"
          height="25"
          className="case-icon"
          alt="Case Icon"
        />
      </button>
      <button
        onClick={() => setActiveTab('contract')}
        className={`icon-tab ${activeTab === 'contract' ? 'active' : ''}`}
        title="Contract"
      >
        <img
          src={activeTab === 'contract' ? iconMap['contract'].active : iconMap['contract'].inactive}
          width="24"
          height="24"
          className="draft-icon"
          alt="Contract Icon"
        />
      </button>
      <button
        onClick={() => setActiveTab('review')}
        className={`icon-tab ${activeTab === 'review' ? 'active' : ''}`}
        title="Review"
      >
        <img
          src={activeTab === 'review' ? iconMap['review'].active : iconMap['review'].inactive}
          className={`review-icon ${activeTab === 'review' ? 'active-review' : ''}`}
          alt="Review Icon"
        />
      </button>
      <button
        onClick={() => setActiveTab('emails')}
        className={`icon-tab ${activeTab === 'emails' ? 'active' : ''}`}
        title="Emails"
      >
        <img
          src={activeTab === 'emails' ? iconMap['emails'].active : iconMap['emails'].inactive}
          width="25"
          height="27"
          className="email-icon"
          alt="Email Icon"
        />
      </button>
      {/* <button
        onClick={() => setActiveTab('history')}
        className={`icon-tab ${activeTab === 'history' ? 'active' : ''}`}
        title="History"
      >
        <img
          src={activeTab === 'history' ? iconMap['history'].active : iconMap['history'].inactive}
          width="30"
          height="30"
          className="history-icon"
          alt="History Icon"
        />
      </button> */}
      <button
        onClick={() => setActiveTab('updates')}
        className={`icon-tab ${activeTab === 'updates' ? 'active' : ''}`}
        title="Updates"
      >
        <img
          src={activeTab === 'updates' ? iconMap['updates'].active : iconMap['updates'].inactive}
          width="30"
          height="26"
          className="updates-icon"
          alt="Updates Icon"
        />
      </button>
    </div>
  );
};

export default IconSideBar;