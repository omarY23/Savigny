// src/Pages/ContractPage/ContractPage.jsx
import React, { useState } from 'react';

const ContractPage = () => {
  const [docType, setDocType] = useState('');
  const [initialDetails, setInitialDetails] = useState('');
  const [referenceContract, setReferenceContract] = useState('');
  const [sections, setSections] = useState([]);
  const [details, setDetails] = useState({});
  const [companyName, setCompanyName] = useState('');
  const [contractThreadId, setContractThreadId] = useState(null); // New state for contract_thread_id
  const [editIndex, setEditIndex] = useState(null);
  const [editChanges, setEditChanges] = useState('');
  const [globalChanges, setGlobalChanges] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setLoading(true);
    setSections([]);
    setMessage('');
    setError('');
    setContractThreadId(null); // Reset contract_thread_id

    try {
      const response = await fetch('http://localhost:5000/lincoln_contract', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          doc_type: docType,
          initial_details: initialDetails,
          reference_contract: referenceContract,
        }),
      });

      const data = await response.json();
      if (response.ok) {
        setMessage(data.message);
        setSections(data.sections);
        setDetails(data.details);
        setCompanyName(data.company_name);
        setDocType(data.doc_type);
        setContractThreadId(data.contract_thread_id); // Store contract_thread_id
      } else {
        setError(`Error: ${data.error}`);
      }
    } catch (err) {
      setError(`Network error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleEditSection = async (index) => {
    setLoading(true);
    setError('');

    try {
      const response = await fetch('http://localhost:5000/lincoln_contract/edit_section', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          index,
          sections,
          details,
          doc_type: docType,
          company_name: companyName,
          contract_thread_id: contractThreadId, // Include contract_thread_id
          changes: editChanges || 'none',
        }),
      });

      const data = await response.json();
      if (response.ok) {
        setSections(data.sections);
        setMessage(data.message);
        setEditIndex(null);
        setEditChanges('');
      } else {
        setError(`Error: ${data.error}`);
      }
    } catch (err) {
      setError(`Network error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleEditWhole = async () => {
    setLoading(true);
    setError('');

    try {
      const response = await fetch('http://localhost:5000/lincoln_contract/edit_whole', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sections,
          details,
          doc_type: docType,
          company_name: companyName,
          contract_thread_id: contractThreadId, // Include contract_thread_id
          global_changes: globalChanges || 'none',
        }),
      });

      const data = await response.json();
      if (response.ok) {
        setSections(data.sections);
        setMessage(data.message);
        setGlobalChanges('');
      } else {
        setError(`Error: ${data.error}`);
      }
    } catch (err) {
      setError(`Network error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: '20px', maxWidth: '800px', margin: '0 auto' }}>
      <h2>Lincoln Contract Generator</h2>
      <form onSubmit={handleGenerate}>
        <div style={{ marginBottom: '15px' }}>
          <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '5px' }}>
            Document Type:
          </label>
          <input
            type="text"
            value={docType}
            onChange={(e) => setDocType(e.target.value)}
            placeholder="e.g., NDA"
            required
            style={{ width: '100%', padding: '8px', border: '1px solid #ddd', borderRadius: '4px', boxSizing: 'border-box' }}
          />
        </div>

        <div style={{ marginBottom: '15px' }}>
          <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '5px' }}>
            Initial Details:
          </label>
          <textarea
            value={initialDetails}
            onChange={(e) => setInitialDetails(e.target.value)}
            rows="4"
            placeholder="e.g., parties=TechCorp and SoftInc, effective_date=2025-01-01, jurisdiction=USA"
            required
            style={{ width: '100%', padding: '8px', border: '1px solid #ddd', borderRadius: '4px', boxSizing: 'border-box' }}
          />
        </div>

        <div style={{ marginBottom: '15px' }}>
          <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '5px' }}>
            Reference Contract:
          </label>
          <textarea
            value={referenceContract}
            onChange={(e) => setReferenceContract(e.target.value)}
            rows="6"
            placeholder="Paste your reference contract here"
            required
            style={{ width: '100%', padding: '8px', border: '1px solid #ddd', borderRadius: '4px', boxSizing: 'border-box' }}
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          style={{
            backgroundColor: '#007BFF',
            color: 'white',
            padding: '10px 20px',
            border: 'none',
            borderRadius: '4px',
            cursor: loading ? 'not-allowed' : 'pointer',
            opacity: loading ? 0.7 : 1,
          }}
        >
          {loading ? 'Generating...' : 'Generate Contract'}
        </button>
      </form>

      {message && <p style={{ marginTop: '20px' }}>{message}</p>}

      {sections.length > 0 && (
        <div style={{ marginTop: '20px' }}>
          <h3>Drafted Contract</h3>
          {sections.map((sec, index) => (
            <div key={index} style={{ marginBottom: '15px', padding: '10px', border: '1px solid #ddd', borderRadius: '4px' }}>
              <h4>{sec.section}</h4>
              <p style={{ whiteSpace: 'pre-wrap' }}>{sec.content}</p>
              <button
                onClick={() => setEditIndex(index)}
                style={{ backgroundColor: '#007BFF', color: 'white', padding: '5px 10px', border: 'none', borderRadius: '4px', cursor: 'pointer' }}
              >
                Edit Section
              </button>
              {editIndex === index && (
                <div style={{ marginTop: '10px' }}>
                  <textarea
                    value={editChanges}
                    onChange={(e) => setEditChanges(e.target.value)}
                    rows="3"
                    placeholder="Enter changes for this section (e.g., 'Add a clause for late payment penalties')"
                    style={{ width: '100%', padding: '8px', border: '1px solid #ddd', borderRadius: '4px', boxSizing: 'border-box' }}
                  />
                  <button
                    onClick={() => handleEditSection(index)}
                    disabled={loading}
                    style={{
                      backgroundColor: '#28A745',
                      color: 'white',
                      padding: '5px 10px',
                      border: 'none',
                      borderRadius: '4px',
                      cursor: loading ? 'not-allowed' : 'pointer',
                      marginTop: '5px',
                    }}
                  >
                    {loading ? 'Saving...' : 'Save Changes'}
                  </button>
                  <button
                    onClick={() => setEditIndex(null)}
                    style={{ backgroundColor: '#6C757D', color: 'white', padding: '5px 10px', border: 'none', borderRadius: '4px', marginLeft: '10px' }}
                  >
                    Cancel
                  </button>
                </div>
              )}
            </div>
          ))}

          <div style={{ marginTop: '20px' }}>
            <h4>Edit Entire Contract</h4>
            <textarea
              value={globalChanges}
              onChange={(e) => setGlobalChanges(e.target.value)}
              rows="3"
              placeholder="Enter global changes (e.g., 'Increase all payment terms by 10%')"
              style={{ width: '100%', padding: '8px', border: '1px solid #ddd', borderRadius: '4px', boxSizing: 'border-box' }}
            />
            <button
              onClick={handleEditWhole}
              disabled={loading}
              style={{
                backgroundColor: '#28A745',
                color: 'white',
                padding: '10px 20px',
                border: 'none',
                borderRadius: '4px',
                cursor: loading ? 'not-allowed' : 'pointer',
                marginTop: '10px',
              }}
            >
              {loading ? 'Saving...' : 'Apply Global Changes'}
            </button>
          </div>
        </div>
      )}

      {error && (
        <div style={{ marginTop: '20px', padding: '10px', border: '1px solid #ddd', borderRadius: '4px', backgroundColor: '#ffe6e6', color: 'red' }}>
          {error}
        </div>
      )}
    </div>
  );
};

export default ContractPage;