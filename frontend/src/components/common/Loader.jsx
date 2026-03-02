import React from 'react';
import './Loader.css'; // Simple CSS spinner

export const Loader = ({ message = "Loading..." }) => (
  <div className="loader-container">
    <div className="spinner"></div>
    {message && <p>{message}</p>}
  </div>
);
