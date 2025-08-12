import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import Home from "../../assets/new icons/home.png";
import HomeActive from "../../assets/new icons/home-active.png";
import Chat from "../../assets/new icons/chat.png";
import ChatActive from "../../assets/new icons/chat-active.png";
import ReviewIcon from "../../assets/new icons/review.png";
import ReviewActive from "../../assets/new icons/review-active.png";
import DraftIcon from "../../assets/new icons/draft.png";
import DraftActive from "../../assets/new icons/draft-active.png";
import MailIcon from "../../assets/new icons/mail.png";
import MailActive from "../../assets//new icons/mail-active.png";
import History from "../../assets/history.png";
import HistoryActive from "../../assets/history.png";
import Updates from "../../assets/updates.png";
import UpdatesActive from "../../assets/updates.png";
import CaseIcon from "../../assets/new icons/case.png";
import CaseActive from "../../assets/new icons/case-active.png";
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
      home: '/home',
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

const IconSideBar = ({ toggleSidebar, currentComponent, isHomePage, isSidebarNarrow }) => {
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

  const handleCaseClick = () => {
    setActiveTab('case');
    if (toggleSidebar) {
      toggleSidebar();
    }
  };

  const handleContractClick = () => {
    setActiveTab('contract');
    if (toggleSidebar) {
      toggleSidebar();
    }
  };

  const handleReviewClick = () => {
    setActiveTab('review');
    if (toggleSidebar) {
      toggleSidebar();
    }
  };

  // Conditionally set the class name for the icon-sidebar div
  const iconSidebarClassName = isSidebarNarrow ? 'icon-sidebar-narrow' : isHomePage ? 'icon-sidebar-home' : 'icon-sidebar';

  return (
    <div className={iconSidebarClassName}>
      <button
        onClick={() => setActiveTab('home')}
        className={`icon-tab ${activeTab === 'home' ? 'active' : ''}`}
        title="Home"
      >
        <img
          src={activeTab === 'home' ? iconMap['home'].active : iconMap['home'].inactive}
          width="17"
          height="17"
          className="home-icon"
          alt="Home Icon"
        />
        <div className='Sidebar-text'>Desk</div>
      </button>
      <button
        onClick={handleChatClick}
        className={`icon-tab ${activeTab === 'chat' ? 'active' : ''}`}
        title="Chat"
      >
        <img
          src={activeTab === 'chat' ? iconMap['chat'].active : iconMap['chat'].inactive}
          width="19"
          height="19"
          className="chat-icon"
          alt="Chat Icon"
        />
        <div className='Sidebar-text'>Counsel</div>
      </button>
      <button
        onClick={handleCaseClick}
        className={`icon-tab ${activeTab === 'case' ? 'active' : ''}`}
        title="Case"
      >
        <img
          src={activeTab === 'case' ? iconMap['case'].active : iconMap['case'].inactive}
          width="19"
          height="19"
          className="case-icon"
          alt="Case Icon"
        />
        <div className='Sidebar-text'>Research</div>
      </button>
      <button
        onClick={handleContractClick}
        className={`icon-tab ${activeTab === 'contract' ? 'active' : ''}`}
        title="Contract"
      >
        <img
          src={activeTab === 'contract' ? iconMap['contract'].active : iconMap['contract'].inactive}
          width="18"
          height="18"
          className="draft-icon"
          alt="Contract Icon"
        />
        <div className='Sidebar-text'>Draft</div>
      </button>
      <button
        onClick={handleReviewClick}
        className={`icon-tab ${activeTab === 'review' ? 'active' : ''}`}
        title="Review"
      >
        <img
          src={activeTab === 'review' ? iconMap['review'].active : iconMap['review'].inactive}
          className={`review-icon ${activeTab === 'review' ? 'active-review' : ''}`}
          alt="Review Icon"
        />
        <div className='Sidebar-text'>Review</div>
      </button>
      <button
        onClick={() => setActiveTab('emails')}
        className={`icon-tab ${activeTab === 'emails' ? 'active' : ''}`}
        title="Emails"
      >
        <img
          src={activeTab === 'emails' ? iconMap['emails'].active : iconMap['emails'].inactive}
          width="20"
          height="20"
          className="email-icon"
          alt="Email Icon"
        />
        <div className='Sidebar-text'>Inbox</div>
      </button>
    </div>
  );
};

export default IconSideBar;