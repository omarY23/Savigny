import React, { useState } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, Outlet } from 'react-router-dom';
import PastConversationsPage from './Pages/PastConversationsPage/PastConversationsPage.jsx';
import StartNewChatPage from './Pages/StartNewChatPage/StartNewChatPage.jsx';
import ChatHistoryPage from './Pages/ChatHistoryPage/ChatHistoryPage.jsx';
import StartNewCasePage from './Pages/StartNewCasePage/StartNewCasePage.jsx';
import CaseHistoryPage from './Pages/CaseHistoryPage/CaseHistoryPage.jsx';
function App() {
  const [activeTab, setActiveTab] = useState('chat'); // Track active tab (chat or case)
  return (
    <Router>
      <div style={{ display: 'flex' }}>
        {/* Sidebar with Tabs for Chat and Case Threads */}
        <div style={{ width: '250px', padding: '20px', backgroundColor: '#F4F4F4' }}>
          <div style={{ marginBottom: '20px' }}>
            <button
              onClick={() => setActiveTab('chat')}
              style={{
                padding: '10px',
                marginRight: '10px',
                backgroundColor: activeTab === 'chat' ? '#007BFF' : '#ccc',
                color: 'white',
                border: 'none',
                borderRadius: '5px',
                cursor: 'pointer'
              }}
            >
              Lincoln Chat
            </button>
            <button
              onClick={() => setActiveTab('case')}
              style={{
                padding: '10px',
                backgroundColor: activeTab === 'case' ? '#007BFF' : '#ccc',
                color: 'white',
                border: 'none',
                borderRadius: '5px',
                cursor: 'pointer'
              }}
            >
              Lincoln Case Scenario
            </button>
          </div>
          <h2>{activeTab === 'chat' ? 'Past Conversations' : 'Past Case Scenarios'}</h2>
          <PastConversationsPage activeTab={activeTab} />
        </div>
        {/* Main Content Area */}
        <div style={{ flex: 1, padding: '20px' }}>
          <h1>Legal AI Chatbot</h1>
          <Routes>
            <Route path="/" element={<StartNewChatPage />} />
            <Route path="/new-chat" element={<StartNewChatPage />} />
            <Route path="/chat/:id" element={<ChatHistoryPage />} />
            <Route path="/new-case" element={<StartNewCasePage />} />
            <Route path="/case/:id" element={<CaseHistoryPage />} />
          </Routes>
        </div>
      </div>
    </Router>
  );
}
export default App;