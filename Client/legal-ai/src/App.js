import React, { useState, useEffect } from "react";
import axios from "axios";
import "./App.css";

function App() {
  const [emails, setEmails] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Fetch emails from the Flask backend
    const fetchEmails = async () => {
      try {
        const response = await axios.get("http://localhost:5000/emails"); // Change URL if necessary
        console.log("Fetched Emails:", response.data); // Debugging log
        setEmails(response.data);
        setLoading(false);
      } catch (error) {
        console.error("Error fetching emails:", error);
        setLoading(false);
      }
    };

    fetchEmails();
  }, []);

  if (loading) {
    return <div className="App">Loading emails...</div>;
  }

  return (
    <div className="App">
      <h1>Legal AI Agent Emails</h1>
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>From</th>
            <th>Subject</th>
            <th>Body</th>
          </tr>
        </thead>
        <tbody>
          {emails.map((email, index) => (
            <tr key={index}>
              <td>{index + 1}</td>
              <td>{email.from}</td>
              <td>{email.subject}</td>
              <td>{email.body}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default App;
