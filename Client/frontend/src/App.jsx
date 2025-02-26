import React from 'react';
import { BrowserRouter as Router, Routes, Route, Link, Outlet } from 'react-router-dom';
import PastConversationsPage from './Pages/PastConversationsPage/PastConversationsPage.jsx';
import StartNewChatPage from './Pages/StartNewChatPage/StartNewChatPage.jsx';
import ChatHistoryPage from './Pages/ChatHistoryPage/ChatHistoryPage.jsx';

function App() {
  return (
    <Router>
      <div style={{ display: 'flex' }}>
        {/* Persistent Sidebar with PastConversationsPage */}
        <div style={{ width: '250px', padding: '20px', backgroundColor: '#f4f4f4' }}>
          <h2>Past Conversations</h2>
          <PastConversationsPage />
        </div>

        {/* Main Content Area with Dynamic Routes */}
        <div style={{ flex: 1, padding: '20px' }}>
          <h1>Legal AI Chatbot</h1>
          <Routes>
            <Route path="/" element={<StartNewChatPage />} /> {/* Default route */}
            <Route path="/new-chat" element={<StartNewChatPage />} />
            <Route path="/chat/:id" element={<ChatHistoryPage />} />
          </Routes>
        </div>
      </div>
    </Router>
  );
}

export default App;