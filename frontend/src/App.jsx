import React from 'react';
import { Outlet } from 'react-router-dom';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { TopNav } from './components/common/TopNav/TopNav';
import { GlobalFooter } from './components/common/GlobalFooter/GlobalFooter';
import './App.css';

function App() {
  return (
    <ErrorBoundary>
      <div className="app-layout">
        <TopNav />
        <main className="main-content">
           <Outlet />
        </main>
        <GlobalFooter />
      </div>
    </ErrorBoundary>
  );
}

export default App;
