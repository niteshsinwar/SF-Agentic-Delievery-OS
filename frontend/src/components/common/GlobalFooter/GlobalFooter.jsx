import React from 'react';
import './GlobalFooter.css';

export const GlobalFooter = () => {
  return (
    <footer className="global-footer">
      <div className="footer-content">
        <div className="footer-brand">
          <div className="footer-logo"></div>
          <p className="footer-copyright">
            &copy; {new Date().getFullYear()} Myridius Enterprise. All rights reserved.
          </p>
        </div>
        
        <div className="footer-utilities">
          <button className="footer-btn">System Status</button>
          <button className="footer-btn">API Documentation</button>
          <button className="footer-btn">Support Center</button>
          <button className="footer-btn">Admin Console</button>
        </div>
      </div>
    </footer>
  );
};
