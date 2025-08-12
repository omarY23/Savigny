import React, { useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

/**
 * This component handles the redirect from the backend after a successful
 * Google OAuth login. It extracts the JWT from the URL, stores it,
 * and then navigates the user to the main application.
 */
function AuthCallback() {
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    // Create a URLSearchParams object from the URL's query string
    const params = new URLSearchParams(location.search);
    // Get the 'token' parameter from the URL
    const token = params.get('token');

    if (token) {
      // If a token is found, store it in localStorage for the API client to use
      console.log("Token received, storing in localStorage.");
      localStorage.setItem('jwt_token', token);
      
      // Redirect the user to the main emails page now that auth is complete
      navigate('/emails');
    } else {
      // If no token is found, something went wrong. Redirect to the login page.
      console.error("Auth callback called without a token.");
      navigate('/login');
    }
  }, [location, navigate]); // This effect runs once when the component mounts

  // Display a loading message while the redirect is processed
  return <div>Please wait, completing authentication...</div>;
}

export default AuthCallback;
