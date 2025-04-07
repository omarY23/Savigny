import React, { useState } from 'react';

const ContractPage = () => {
  const [docType, setDocType] = useState('');
  const [initialDetails, setInitialDetails] = useState('');
  const [referenceContract, setReferenceContract] = useState('');
  const [drafts, setDrafts] = useState([]); // Array of drafts, each with { sections, created_at, isEdited: boolean }
  const [details, setDetails] = useState({});
  const [companyName, setCompanyName] = useState('');
  const [contractThreadId, setContractThreadId] = useState(null);
  const [editIndex, setEditIndex] = useState(null);
  const [editChanges, setEditChanges] = useState('');
  const [globalChanges, setGlobalChanges] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setLoading(true);
    setDrafts([]);
    setMessage('');
    setError('');
    setContractThreadId(null);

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
        setDrafts([{ sections: data.sections, created_at: new Date().toISOString(), isEdited: false }]);
        setDetails(data.details);
        setCompanyName(data.company_name);
        setDocType(data.doc_type);
        setContractThreadId(data.contract_thread_id);
      } else {
        setError(`Error: ${data.error}`);
      }
    } catch (err) {
      setError(`Network error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleEditSection = async (draftIndex, sectionIndex) => {
    setLoading(true);
    setError('');

    const draft = drafts[draftIndex];
    const sections = draft.sections;
    try {
      const response = await fetch('http://localhost:5000/lincoln_contract/edit_section', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          index: sectionIndex,
          sections,
          details,
          doc_type: docType,
          company_name: companyName,
          contract_thread_id: contractThreadId,
          changes: editChanges || 'none',
        }),
      });

      const data = await response.json();
      if (response.ok) {
        const newSections = [...sections];
        newSections[sectionIndex] = data.sections[sectionIndex];
        setDrafts([...drafts, { sections: newSections, created_at: new Date().toISOString(), isEdited: false }]);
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

    const latestDraft = drafts[drafts.length - 1];
    const sectionsToEdit = latestDraft.sections;
    try {
      const response = await fetch('http://localhost:5000/lincoln_contract/edit_whole', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sections: sectionsToEdit,
          details,
          doc_type: docType,
          company_name: companyName,
          contract_thread_id: contractThreadId,
          global_changes: globalChanges || 'none',
        }),
      });

      const data = await response.json();
      if (response.ok) {
        setDrafts([
          ...drafts,
          {
            sections: data.revised_sections,
            created_at: new Date().toISOString(),
            isEdited: true,
          },
        ]);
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

      {drafts.length > 0 && (
        <div style={{ marginTop: '20px' }}>
          <h3>Contract Draft History</h3>
          <div style={{ maxHeight: '500px', overflowY: 'auto', border: '1px solid #ddd', padding: '10px', borderRadius: '4px' }}>
            {drafts.map((draft, draftIndex) => (
              <div key={draftIndex} style={{ marginBottom: '30px' }}>
                <h4 style={{ color: '#007BFF' }}>
                  {draft.isEdited ? 'Edited Contract' : 'Initial Contract'} (Created: {draft.created_at})
                </h4>
                {draft.sections.map((sec, sectionIndex) => (
                  <div
                    key={sectionIndex}
                    style={{
                      marginBottom: '15px',
                      padding: '10px',
                      border: '1px solid #ddd',
                      borderRadius: '4px',
                      backgroundColor: draft.isEdited ? '#e6ffe6' : '#f9f9f9',
                    }}
                  >
                    <h6>{sec.section}</h6>
                    <p style={{ whiteSpace: 'pre-wrap' }}>{sec.content}</p>
                    <button
                      onClick={() => setEditIndex(`${draftIndex}-${sectionIndex}`)}
                      style={{ backgroundColor: '#007BFF', color: 'white', padding: '5px 10px', border: 'none', borderRadius: '4px', cursor: 'pointer' }}
                    >
                      Edit Section
                    </button>
                    {editIndex === `${draftIndex}-${sectionIndex}` && (
                      <div style={{ marginTop: '10px' }}>
                        <textarea
                          value={editChanges}
                          onChange={(e) => setEditChanges(e.target.value)}
                          rows="3"
                          placeholder="Enter changes for this section (e.g., 'Add a clause for late payment penalties')"
                          style={{ width: '100%', padding: '8px', border: '1px solid #ddd', borderRadius: '4px', boxSizing: 'border-box' }}
                        />
                        <button
                          onClick={() => handleEditSection(draftIndex, sectionIndex)}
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
                          {loading ? 'Generating...' : 'Generate Edited Section'}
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
              </div>
            ))}
          </div>

          <div style={{ marginTop: '20px' }}>
            <h4>Edit Latest Contract</h4>
            <textarea
              value={globalChanges}
              onChange={(e) => setGlobalChanges(e.target.value)}
              rows="3"
              placeholder="Enter global changes (e.g., 'Increase all payment terms by 10%')"
              style={{ width: '100%', padding: '8px', border: '1px solid #ddd', borderRadius: '4px', boxSizing: 'border-box' }}
            />
            <button
              onClick={handleEditWhole}
              disabled={loading || drafts.length === 0}
              style={{
                backgroundColor: '#28A745',
                color: 'white',
                padding: '10px 20px',
                border: 'none',
                borderRadius: '4px',
                cursor: loading || drafts.length === 0 ? 'not-allowed' : 'pointer',
                marginTop: '10px',
              }}
            >
              {loading ? 'Generating...' : 'Generate New Edited Version'}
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