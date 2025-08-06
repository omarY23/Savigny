import React, { useState, useEffect } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import config from './../../../config.js';

const ProtectedRoute = () => {
  const [isAuthenticated, setIsAuthenticated] = useState(null);
  const location = useLocation();

  useEffect(() => {
    const checkAuth = async () => {
      console.log('ProtectedRoute: Checking authentication...');
      const token = localStorage.getItem('token');

      if (!token) {
        console.log('ProtectedRoute: No token found in localStorage.');
        setIsAuthenticated(false);
        return;
      }

      console.log('ProtectedRoute: Token found:', token); // Log the token

      try {
        const response = await fetch(`${config.backendUrl}/check-auth`, {
          headers: {
            // Ensure the Authorization header is formatted correctly
            Authorization: `Bearer ${token}`,
          },
        });

        const data = await response.json();
        console.log('ProtectedRoute: /check-auth response status:', response.status);
        console.log('ProtectedRoute: /check-auth response data:', data); // Log the response data

        if (!response.ok) {
            // If the response is not OK, log the specific error message from the server
            console.error('Authentication check failed:', data.msg || 'Unknown error');
            setIsAuthenticated(false);
        } else {
            setIsAuthenticated(data.isAuthenticated);
        }

      } catch (error) {
        console.error('Error during fetch in ProtectedRoute:', error);
        setIsAuthenticated(false);
      }
    };

    checkAuth();
  }, [location]); // Rerun on location change to re-validate

  // Display a loading indicator while checking authentication
  if (isAuthenticated === null) {
    return <div>Loading...</div>;
  }

  // If authenticated, render the child routes. Otherwise, navigate to login.
  return isAuthenticated ? (
    <Outlet />
  ) : (
    <Navigate to="/login" state={{ from: location }} replace />
  );
};

export default ProtectedRoute;
