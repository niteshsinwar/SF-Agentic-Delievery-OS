import React, { useState } from 'react';
import './SecretInput.css';

const EyeIcon = ({ show }) => show ? (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/>
        <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/>
        <line x1="1" y1="1" x2="23" y2="23"/>
    </svg>
) : (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
        <circle cx="12" cy="12" r="3"/>
    </svg>
);

export const SecretInput = ({ label, value, onChange, placeholder, hint }) => {
    const [show, setShow] = useState(false);
    return (
        <div className="secret-field">
            <label>{label}</label>
            <div className="secret-wrap">
                <input
                    type={show ? 'text' : 'password'}
                    value={value}
                    onChange={onChange}
                    placeholder={placeholder}
                    autoComplete="off"
                    className="secret-input"
                />
                <button type="button" className="eye-btn" onClick={() => setShow(s => !s)}>
                    <EyeIcon show={show} />
                </button>
            </div>
            {hint && <div className="field-hint">{hint}</div>}
        </div>
    );
};
