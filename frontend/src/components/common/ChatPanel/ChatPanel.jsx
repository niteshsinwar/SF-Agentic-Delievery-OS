import React, { useState, useEffect, useRef, useMemo } from 'react';
import { useAgentChat } from '../../../hooks/useAgentChat';
import { useToast } from '../Toast';
import './ChatPanel.css';

const TABS = {
  CHAT: 'chat',
  FILES: 'files',
  COMPONENTS: 'components'
};

const ChatPanel = ({
  projectId,
  stage,
  onFileGenerated,
  inputFiles = [],
  onUpload,
  onDeleteFile,
  uploading,
  uploadError,
  chatDisabled,
  packageComponents = [],
  readOnly = false,
  historicalMessages = null
}) => {
  const { confirm } = useToast();

  const chatOptions = useMemo(() => ({
    onOutputReady: (filename) => {
      console.log('Output file ready:', filename);
      if (onFileGenerated) onFileGenerated();
    }
  }), [onFileGenerated]);

  // Only use live chat when not in read-only mode
  const { messages: liveMessages, isConnected, isTyping, error, sendMessage, reconnect, clearConversation } = useAgentChat(
    projectId,
    stage,
    chatOptions,
    !readOnly // disable live connection in read-only mode
  );

  // Use historical messages in read-only mode, otherwise use live messages
  const messages = readOnly && historicalMessages ? historicalMessages : liveMessages;

  const [activeTab, setActiveTab] = useState(TABS.CHAT);
  const [inputValue, setInputValue] = useState('');
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);

  const scrollToBottom = () => {
    if (activeTab === TABS.CHAT) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isTyping, activeTab]);

  const handleSend = (e) => {
    e.preventDefault();
    if (!inputValue.trim()) return;

    sendMessage(inputValue);
    setInputValue('');
  };

  const handleFileSelect = async (e) => {
    const files = Array.from(e.target.files);
    if (files.length > 0 && onUpload) {
      await onUpload(files);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  return (
    <div className="chat-panel-container">
      <div className="chat-header">
        <div className="chat-tabs">
          <button 
            className={`chat-tab-btn ${activeTab === TABS.CHAT ? 'active' : ''}`}
            onClick={() => setActiveTab(TABS.CHAT)}
          >
            Chat
          </button>
          <button 
            className={`chat-tab-btn ${activeTab === TABS.FILES ? 'active' : ''}`}
            onClick={() => setActiveTab(TABS.FILES)}
          >
            Input Files <span className="tab-badge">{inputFiles.length}</span>
          </button>
          {stage === 'development' && (
            <button 
              className={`chat-tab-btn ${activeTab === TABS.COMPONENTS ? 'active' : ''}`}
              onClick={() => setActiveTab(TABS.COMPONENTS)}
            >
              Components <span className="tab-badge">{packageComponents.length}</span>
            </button>
          )}
        </div>
        <div className="connection-status">
           {readOnly ? (
             <span className="read-only-indicator">📋 Read-only</span>
           ) : (
             <>
               <span className={`status-dot ${isConnected ? 'connected' : 'disconnected'}`}></span>
               {isConnected ? 'Connected' : 'Disconnected'}
               {!isConnected && <button onClick={reconnect} className="reconnect-btn">Retry</button>}
               {messages.length > 0 && (
                 <button
                   onClick={async () => {
                     const confirmed = await confirm({
                       title: 'Restart Session',
                       message: 'Are you sure you want to restart the session? This will clear all chat history.',
                       confirmText: 'Restart',
                       cancelText: 'Cancel',
                       variant: 'warning'
                     });
                     if (confirmed) {
                       clearConversation();
                     }
                   }}
                   className="reconnect-btn restart-btn"
                   title="Clear all messages and start a new session"
                 >
                   Restart Session
                 </button>
               )}
             </>
           )}
        </div>
      </div>

      {activeTab === TABS.CHAT && (
        <>
          <div className={`chat-messages ${readOnly ? 'read-only' : ''}`}>
            {messages.length === 0 ? (
              <div className="empty-chat">
                <p>{readOnly ? 'No conversation history for this stage.' : 'No conversation yet for this stage.'}</p>
                {!readOnly && <p className="hint">Say hello to the agent to get started!</p>}
              </div>
            ) : (
              messages.map((msg, index) => (
                <div key={index} className={`message-bubble ${msg.role}`}>
                  <div className="message-content">
                    {msg.content}
                    {msg.isStreaming && <span className="cursor-blink">|</span>}
                  </div>
                </div>
              ))
            )}

            {!readOnly && isTyping && messages[messages.length - 1]?.isStreaming !== true && (
              <div className="message-bubble assistant typing-indicator">
                <span></span><span></span><span></span>
              </div>
            )}

            {!readOnly && error && <div className="chat-error">{error}</div>}
            <div ref={messagesEndRef} />
          </div>

          {!readOnly && uploadError && <div className="chat-error upload-error">{uploadError}</div>}

          {/* Input area - hidden in read-only mode */}
          {!readOnly && (
            <form className="chat-input-area" onSubmit={handleSend}>
              {/* Hidden File Input */}
              <input
                type="file"
                multiple
                style={{ display: 'none' }}
                ref={fileInputRef}
                onChange={handleFileSelect}
              />

              {/* Attachment Button */}
              <button
                type="button"
                className="attach-btn"
                onClick={() => fileInputRef.current?.click()}
                disabled={uploading || !isConnected || chatDisabled}
                title="Upload Support Document"
              >
                📎
              </button>

              <input
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                placeholder={
                  chatDisabled
                    ? "Select a ticket from the Kanban board to chat."
                    : uploading
                      ? "Uploading file..."
                      : (isConnected ? "Type a message to the agent..." : "Connecting...")
                }
                disabled={!isConnected || isTyping || uploading || chatDisabled}
              />
              <button
                type="submit"
                className="send-btn"
                disabled={!isConnected || isTyping || !inputValue.trim() || uploading || chatDisabled}
              >
                ➤
              </button>
            </form>
          )}
        </>
      )}

      {activeTab === TABS.FILES && (
        <div className="chat-files-view">
          {inputFiles.length === 0 ? (
            <div className="empty-chat empty-files">
              <span className="empty-icon">📄</span>
              <p>{readOnly ? 'No input documents were uploaded for this stage.' : 'No input documents uploaded yet.'}</p>
              {!readOnly && (
                <>
                  <button
                    className="alt-upload-btn primary-btn"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={uploading}
                  >
                    {uploading ? 'Uploading...' : 'Upload File'}
                  </button>
                  {/* Hidden file input for empty state upload */}
                  <input
                    type="file"
                    multiple
                    style={{ display: 'none' }}
                    ref={fileInputRef}
                    onChange={handleFileSelect}
                  />
                </>
              )}
            </div>
          ) : (
            <div className="file-list-container">
              <ul className="clean-file-list">
                {inputFiles.map(f => (
                  <li key={f} className="file-item">
                     <div className="file-info">
                       <span className="file-icon">📄</span>
                       <span className="file-name">{f}</span>
                     </div>
                     {!readOnly && onDeleteFile && (
                       <div className="file-actions">
                         <button
                           className="icon-btn delete-btn"
                           onClick={() => onDeleteFile(f)}
                           title="Delete File"
                         >
                           🗑️
                         </button>
                       </div>
                     )}
                  </li>
                ))}
              </ul>

              {!readOnly && (
                <div className="files-footer">
                  <button
                    className="alt-upload-btn primary-btn"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={uploading}
                  >
                    {uploading ? 'Uploading...' : '+ Upload More'}
                  </button>
                  <input
                    type="file"
                    multiple
                    style={{ display: 'none' }}
                    ref={fileInputRef}
                    onChange={handleFileSelect}
                  />
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {activeTab === TABS.COMPONENTS && stage === 'development' && (
        <div className="chat-components-view">
          {packageComponents.length === 0 ? (
            <div className="empty-chat empty-files">
               <span className="empty-icon">📦</span>
               <p>No components currently defined in package.xml.</p>
               <p className="hint">The agent will add components here automatically when making changes.</p>
            </div>
          ) : (
             <div className="file-list-container">
               <ul className="clean-file-list" style={{ padding: '0 10px' }}>
                 {packageComponents.map((comp, idx) => (
                   <li key={`${comp.type}-${comp.name}-${idx}`} className="file-item" style={{display: 'flex', flexDirection: 'column', alignItems: 'flex-start', padding: '10px', gap: '4px'}}>
                      <div className="file-info" style={{width: '100%'}}>
                        <span className="file-icon" style={{fontSize: '1rem', marginRight: '8px'}}>📦</span>
                        <span className="file-name" style={{fontWeight: '600'}}>{comp.name}</span>
                      </div>
                      <div style={{fontSize: '0.8rem', color: '#64748b', marginLeft: '26px'}}>
                         {comp.type}
                      </div>
                   </li>
                 ))}
               </ul>
             </div>
          )}
        </div>
      )}
    </div>
  );
};

export default ChatPanel;
