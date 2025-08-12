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
import LoginPage from './Pages/LoginPage/LoginPage.jsx';
import SignupPage from './Pages/SignupPage/SignupPage.jsx';
import ProtectedRoute from './Pages/components/ProtectedRoute.jsx';
import LandingPage from './Pages/LandingPage/LandingPage.jsx';
import './App.css';

function AppContent() {
  const [contractThreads, setContractThreads] = useState([]);
  const [reviewThreads, setReviewThreads] = useState([]);
  const [overflowText, setOverflowText] = useState('');
  const headerRef = useRef(null);
  const location = useLocation();

  // Define routes where the sidebar should be hidden
  const hideSidebarRoutes = ['/','/login', '/signup'];
  const shouldHideSidebar = hideSidebarRoutes.some(route => 
    location.pathname === route || (route !== '/home' && location.pathname.startsWith(`${route}/`))
  );

  const isLandingPage = location.pathname === '/';

  const homeLikePages = ['/home', '/chat', '/case', '/contract', '/review/new','/emails'];
  const isHomePage = homeLikePages.includes(location.pathname);

  // Detect history thread routes (e.g., /chat/:id, /case/:id, /contract/:id, /review/history/:id)
  const isHistoryThread = location.pathname.match(/^\/(chat|case|contract)\/[^/]+$/) || location.pathname.match(/^\/review\/history\/[^/]+$/);

  // Conditionally set the sidebar class name and mode
  const sidebarClassName = (isHomePage && !isHistoryThread) ? 'left-sidebar-home' : 'left-sidebar';
  const isSidebarNarrow = isHistoryThread; // Narrow mode when history thread is active


  useEffect(() => {
    // Helper function to create authorization headers
    const getAuthHeaders = () => {
      const token = localStorage.getItem('jwt_token'); // Assumes token is stored in localStorage
      if (!token) return {};
      return {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json'
      };
    };

    const fetchContractThreads = async () => {
      try {
        const headers = getAuthHeaders();
        if (!headers.Authorization) {
            console.log("No auth token found, skipping fetch for contract threads.");
            return; // Don't fetch if no token
        }
        const response = await fetch(`${config.backendUrl}/get_contract_threads`, { headers });
        if (!response.ok) {
          // If token is expired or invalid, server will return 401/422
          if (response.status === 401 || response.status === 422) {
            console.error("Auth error fetching contract threads. Token might be invalid or expired.");
            // Optionally, trigger logout logic here
          }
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
        const headers = getAuthHeaders();
        if (!headers.Authorization) {
            console.log("No auth token found, skipping fetch for review threads.");
            return; // Don't fetch if no token
        }
        const response = await fetch(`${config.backendUrl}/get_review_threads`, { headers });
        if (!response.ok) {
          if (response.status === 401 || response.status === 422) {
            console.error("Auth error fetching review threads. Token might be invalid or expired.");
          }
          throw new Error(`Failed to fetch review threads: ${response.status}`);
        }
        const data = await response.json();
        setReviewThreads(data.review_threads || []);
      } catch (error) {
        console.error('Error fetching review threads:', error);
        setReviewThreads([]);
      }
    };

    // We only fetch this data if the user is likely logged in (not on public pages)
    if (!shouldHideSidebar) {
        fetchContractThreads();
        fetchReviewThreads();
    }
  }, [shouldHideSidebar]);

  // This effect seems complex and might be for a specific header component.
  // It's kept as is.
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
        requestAnimationFrame(calculateOverflow);
      }).catch((err) => {
        console.error('Font loading failed:', err);
        requestAnimationFrame(calculateOverflow);
      });
    } else {
        requestAnimationFrame(calculateOverflow);
    }
  }, []);

  return (
    <div className="app-container">
      {!shouldHideSidebar && (
        <div className={sidebarClassName}>
                  <IconSideBar
                    isHomePage={isHomePage && !isHistoryThread}
                    isSidebarNarrow={isSidebarNarrow}
                    currentComponent={
                      location.pathname.startsWith('/chat') ? 'chat' :
                      location.pathname.startsWith('/case') ? 'case' :
                      location.pathname.startsWith('/contract') ? 'contract' :
                      location.pathname.startsWith('/review') ? 'review' :
                      location.pathname.startsWith('/emails') ? 'emails' :
                      location.pathname === '/home' ? 'home' : 'home'
                    }
                  />
                  </div>
      )}
      <div className={isLandingPage ? "lp-main-content" : "main-content"}>
        <Routes>
          {/* Public Routes - No login required */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignupPage />} />

          {/* Protected Routes - User must be logged in */}
          <Route element={<ProtectedRoute />}>
            <Route path="/home" element={<HomePage />} />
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
          </Route>

          {/* Fallback Route - Redirects to landing page if no match is found */}
          <Route path="*" element={<LandingPage />} />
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