// src/App.jsx
import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, Outlet } from 'react-router-dom';
import PastConversationsPage from './Pages/PastConversationsPage/PastConversationsPage.jsx';
import StartNewChatPage from './Pages/StartNewChatPage/StartNewChatPage.jsx';
import ChatHistoryPage from './Pages/ChatHistoryPage/ChatHistoryPage.jsx';
import StartNewCasePage from './Pages/StartNewCasePage/StartNewCasePage.jsx';
import CaseHistoryPage from './Pages/CaseHistoryPage/CaseHistoryPage.jsx';
import ContractPage from './Pages/ContractPage/ContractPage.jsx';
import ContractHistoryPage from './Pages/ContractHistoryPage/ContractHistoryPage.jsx'; // New import

function App() {
  const [activeTab, setActiveTab] = useState('chat');
  const [contractThreads, setContractThreads] = useState([]);

  // Fetch contract threads when switching to contract tab
  useEffect(() => {
    if (activeTab === 'contract') {
      fetchContractThreads();
    }
  }, [activeTab]);

  const fetchContractThreads = async () => {
    try {
      const response = await fetch('http://127.0.0.1:5000/get_contract_threads');
      const data = await response.json();
      setContractThreads(data.threads);
    } catch (error) {
      console.error('Error fetching contract threads:', error);
    }
  };

  return (
    <Router>
      <div style={{ display: 'flex' }}>
        {/* Sidebar with Tabs for Chat, Case, and Contract */}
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
                cursor: 'pointer',
              }}
            >
              Lincoln Chat
            </button>
            <button
              onClick={() => setActiveTab('case')}
              style={{
                padding: '10px',
                marginRight: '10px',
                backgroundColor: activeTab === 'case' ? '#007BFF' : '#ccc',
                color: 'white',
                border: 'none',
                borderRadius: '5px',
                cursor: 'pointer',
              }}
            >
              Lincoln Case
            </button>
            <button
              onClick={() => setActiveTab('contract')}
              style={{
                padding: '10px',
                backgroundColor: activeTab === 'contract' ? '#007BFF' : '#ccc',
                color: 'white',
                border: 'none',
                borderRadius: '5px',
                cursor: 'pointer',
              }}
            >
              Lincoln Contract
            </button>
          </div>

          {/* Conditional Sidebar Content */}
          {activeTab === 'contract' ? (
            <div>
              <h2>Past Contracts</h2>
              <Link to="/contract" style={{ textDecoration: 'none', color: '#007BFF', display: 'block', marginBottom: '10px' }}>
                Generate New Contract
              </Link>
              {contractThreads.map((thread) => (
                <Link
                  key={thread.id}
                  to={`/contract/${thread.id}`}
                  style={{ textDecoration: 'none', color: '#007BFF', display: 'block', marginBottom: '10px' }}
                >
                  {thread.prompt.substring(0, 30)}... (ID: {thread.id})
                </Link>
              ))}
            </div>
          ) : (
            <>
              <h2>{activeTab === 'chat' ? 'Past Conversations' : 'Past Case Scenarios'}</h2>
              <PastConversationsPage activeTab={activeTab} />
            </>
          )}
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
            <Route path="/contract" element={<ContractPage />} />
            <Route path="/contract/:id" element={<ContractHistoryPage />} /> {/* New route */}
          </Routes>
        </div>
      </div>
    </Router>
  );
}

export default App;