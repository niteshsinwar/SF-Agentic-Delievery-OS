import React from 'react';

export const ErrorMessage = ({ error, onRetry }) => {
    if (!error) return null;

    // Handle error objects, strings, or other types
    const errorMessage = typeof error === 'string'
        ? error
        : error?.message || 'An unexpected error occurred';

    return (
        <div style={{
            padding: '1rem',
            margin: '1rem 0',
            backgroundColor: 'rgba(255, 0, 0, 0.1)',
            borderLeft: '4px solid #ff4d4f',
            color: '#cf1322',
            borderRadius: '4px'
        }}>
            <h4 style={{marginTop: 0, marginBottom: "0.5rem"}}>Oops! Something went wrong</h4>
            <p style={{margin: 0}}>{errorMessage}</p>
            {onRetry && (
                 <button 
                  onClick={onRetry} 
                  style={{ marginTop: '1rem', padding: '0.4rem 1rem', cursor: 'pointer', backgroundColor: '#ff4d4f', color: 'white', border: 'none', borderRadius: '4px'}}
                 >
                    Retry
                </button>
            )}
        </div>
    );
};
