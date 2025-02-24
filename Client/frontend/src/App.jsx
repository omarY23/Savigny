import React, { useState, useEffect } from 'react';

function App() {
    const [prompt, setPrompt] = useState('');
    const [chatThreadId, setChatThreadId] = useState(null);
    const [messages, setMessages] = useState([]);
    const [threads, setThreads] = useState([]); // Store list of chat threads

    // Fetch existing chat threads on page load
    useEffect(() => {
        fetchChatThreads();
    }, []);

    // Fetch list of existing chat threads
    const fetchChatThreads = async () => {
        try {
            const response = await fetch('http://localhost:5000/get_chat_threads');
            const data = await response.json();
            setThreads(data.threads);
        } catch (error) {
            console.error('Error fetching chat threads:', error);
        }
    };

    // Function to start a new chat thread
    const startNewChat = async () => {
        if (!prompt.trim()) {
            alert("Please enter a case scenario to start a new chat.");
            return;
        }

        try {
            const response = await fetch('http://localhost:5000/start-chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ prompt }),
            });
            const data = await response.json();
            setChatThreadId(data.chat_thread_id);
            setMessages([]); // Reset chat messages for the new thread
            fetchChatThreads(); // Refresh thread list
        } catch (error) {
            console.error('Error starting chat:', error);
        }
    };

    // Function to select an existing chat thread
    const selectChatThread = async (threadId) => {
        setChatThreadId(threadId);
        fetchChatHistory(threadId);
    };

    // Function to fetch chat history for a selected thread
    const fetchChatHistory = async (threadId) => {
        try {
            const response = await fetch(`http://localhost:5000/get_chat_history/${threadId}`);
            const data = await response.json();
            setMessages(data.messages);
        } catch (error) {
            console.error('Error fetching chat history:', error);
        }
    };

    // Function to send a message in the selected chat thread
    const sendMessage = async () => {
        if (!chatThreadId) {
            alert("Please start a new chat or select an existing one.");
            return;
        }

        if (!prompt.trim()) {
            alert("Please enter a message.");
            return;
        }

        try {
            const response = await fetch('http://localhost:5000/send_message', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ chat_thread_id: chatThreadId, user_message: prompt }),
            });

            const data = await response.json();
            setMessages([...messages, { user_message: prompt, bot_response: "Processing..." }]);
            setPrompt(""); // Clear input field

            pollForResponse(chatThreadId);
        } catch (error) {
            console.error('Error sending message:', error);
        }
    };

    // Poll for AI response after sending a message
    const pollForResponse = async (threadId) => {
        let attempts = 0;
        while (attempts < 10) {
            await new Promise(resolve => setTimeout(resolve, 5000)); // Wait 5 seconds
            const response = await fetch(`http://localhost:5000/get_chat_history/${threadId}`);
            const data = await response.json();

            if (data.messages[data.messages.length - 1].bot_response !== "Processing...") {
                setMessages(data.messages);
                break;
            }
            attempts++;
        }
    };

    return (
        <div>
            <h1>Legal AI Chatbot</h1>

            {/* List of past chat threads */}
            <h2>Past Conversations</h2>
            <ul>
                {threads.map((thread) => (
                    <li key={thread.id}>
                        <button onClick={() => selectChatThread(thread.id)}>
                            {thread.prompt} (ID: {thread.id})
                        </button>
                    </li>
                ))}
            </ul>

            {/* New chat option */}
            <h2>Start a New Chat</h2>
            <input
                type="text"
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder="Enter case scenario..."
            />
            <button onClick={startNewChat}>Start Chat</button>

            {/* Chat history */}
            {chatThreadId && (
                <>
                    <h2>Chat History</h2>
                    <div>
                        {messages.map((msg, index) => (
                            <div key={index} style={{ marginBottom: "10px", padding: "10px", border: "1px solid #ccc" }}>
                                <p><strong>You:</strong> {msg.user_message}</p>
                                <p><strong>AI:</strong> {msg.bot_response || "Processing..."}</p>
                            </div>
                        ))}
                    </div>

                    {/* Send message */}
                    <input
                        type="text"
                        value={prompt}
                        onChange={(e) => setPrompt(e.target.value)}
                        placeholder="Type your message..."
                    />
                    <button onClick={sendMessage}>Send</button>
                </>
            )}
        </div>
    );
}

export default App;
