import React, { useState, useEffect, useRef } from 'react';
import { BrowserRouter as Router, Routes, Route, useLocation } from 'react-router-dom';
import config from './../config.js'; // Import the config file
import ContractPage from './Pages/ContractPage/ContractPage.jsx';
import ContractHistoryPage from './Pages/ContractHistoryPage/ContractHistoryPage.jsx';
import HomePage from './Pages/HomePage/HomePage.jsx';
import ReviewPage from './Pages/ReviewPage/ReviewPage.jsx';
import ReviewHistoryPage from './Pages/ReviewHistoryPage/ReviewHistoryPage.jsx';
import ChatPage from './Pages/ChatPage/ChatPage.jsx';
import CasePage from './Pages/CasePage/CasePage.jsx';
import EmailPage from './Pages/EmailPage/EmailPage.jsx';
import IconSideBar from './Pages/IconSidebar/IconSidebar.jsx';
import './App.css';

function AppContent() {
  const [contractThreads, setContractThreads] = useState([]);
  const [reviewThreads, setReviewThreads] = useState([]);
  const [overflowText, setOverflowText] = useState('');
  const headerRef = useRef(null);
  const location = useLocation(); // Get the current route

  // Define routes where the sidebar should be hidden
  const hideSidebarRoutes = ['/chat', '/case'];
  const shouldHideSidebar = hideSidebarRoutes.some(route => 
    location.pathname === route || location.pathname.startsWith(`${route}/`)
  );

  useEffect(() => {
    const fetchContractThreads = async () => {
      try {
        const response = await fetch(`${config.backendUrl}/get_contract_threads`);
        if (!response.ok) {
          throw new Error(`Failed to fetch contract threads: ${response.status}`);
        }
        const data = await response.json();
        setContractThreads(data.threads || []);
      } catch (error) {
        console.error('Error fetching contract threads:', error);
        setContractThreads([]);
      }
    };

    const fetchReviewThreads = async () => {
      try {
        const response = await fetch(`${config.backendUrl}/get_review_threads`);
        if (!response.ok) {
          throw new Error(`Failed to fetch review threads: ${response.status}`);
        }
        const data = await response.json();
        setReviewThreads(data.review_threads || []);
      } catch (error) {
        console.error('Error fetching review threads:', error);
        setReviewThreads([]);
      }
    };

    fetchContractThreads();
    fetchReviewThreads();
  }, []);

  useEffect(() => {
    if (!headerRef.current) return;

    const calculateOverflow = () => {
      const header = headerRef.current;
      const containerHeight = header.parentElement.offsetWidth;
      const tempSpan = document.createElement('span');
      tempSpan.style.fontSize = '0.9rem';
      tempSpan.style.fontFamily = '"Inter", sans-serif';
      tempSpan.style.fontWeight = '500';
      tempSpan.style.visibility = 'hidden';
      tempSpan.style.position = 'absolute';
      tempSpan.style.whiteSpace = 'nowrap';
      tempSpan.style.display = 'inline-block';
      tempSpan.textContent = header.textContent;
      document.body.appendChild(tempSpan);

      const textWidth = tempSpan.offsetWidth;
      if (textWidth > containerHeight) {
        const fullText = header.textContent;
        let visibleText = '';

        for (let i = 0; i < fullText.length; i++) {
          tempSpan.textContent = fullText.substring(0, i + 1);
          if (tempSpan.offsetWidth > containerHeight) {
            visibleText = fullText.substring(0, i);
            break;
          }
        }

        const overflowingText = fullText.substring(visibleText.length);
        setOverflowText(overflowingText);
      } else {
        setOverflowText('');
      }

      document.body.removeChild(tempSpan);
    };

    if (document.fonts) {
      document.fonts.ready.then(() => {
        const rafId = requestAnimationFrame(() => {
          calculateOverflow();
        });
        return () => cancelAnimationFrame(rafId);
      }).catch((err) => {
        console.error('Font loading failed:', err);
        const rafId = requestAnimationFrame(() => {
          calculateOverflow();
        });
        return () => cancelAnimationFrame(rafId);
      });
    } else {
      const rafId = requestAnimationFrame(() => {
        calculateOverflow();
      });
      return () => cancelAnimationFrame(rafId);
    }
  }, []);

  return (
    <div className="app-container">
      {!shouldHideSidebar && (
        <div className="left-sidebar">
          <IconSideBar />
        </div>
      )}
      <div className="main-content">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/chat/:id" element={<ChatPage />} />
          <Route path="/case" element={<CasePage />} />
          <Route path="/case/:id" element={<CasePage />} />
          <Route path="/emails" element={<EmailPage />} />
          <Route path="/contract" element={<ContractPage />} />
          <Route path="/contract/:id" element={<ContractHistoryPage />} />
          <Route path="/review/new" element={<ReviewPage />} />
          <Route path="/review/history/:id" element={<ReviewHistoryPage overflowText={overflowText} />} />
          <Route path="/history" element={<HomePage />} />
          <Route path="/updates" element={<HomePage />} />
          <Route path="*" element={<HomePage />} />
        </Routes>
      </div>
    </div>
  );
}

function App() {
  return (
    <Router>
      <AppContent />
    </Router>
  );
}

export default App;