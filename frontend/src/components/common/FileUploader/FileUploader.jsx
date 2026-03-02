import React, { useCallback, useRef, useState } from 'react';
import { ALLOWED_MIME_TYPES, ALLOWED_FILE_TYPES } from '../../../utils/constants';
import { useToast } from '../Toast';
import './FileUploader.css';

const FileUploader = ({ onFilesSelected, uploading, error }) => {
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef(null);
  const { toast } = useToast();

  const handleDrag = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
  }, []);

  const handleDragIn = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.dataTransfer.items && e.dataTransfer.items.length > 0) {
      setIsDragging(true);
    }
  }, []);

  const handleDragOut = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  }, []);

  const processFiles = (files) => {
    // Basic frontend validation against allowed types
    const validFiles = Array.from(files).filter(file => {
      const extension = '.' + file.name.split('.').pop().toLowerCase();
      // Permit either expected extension or appropriate mime type
      return ALLOWED_FILE_TYPES.includes(extension) || ALLOWED_MIME_TYPES.includes(file.type);
    });

    if (validFiles.length > 0) {
      onFilesSelected(validFiles);
    } else {
      toast.warning('Invalid file format. Please upload only .md or .txt files.');
    }
  };

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      processFiles(e.dataTransfer.files);
      e.dataTransfer.clearData();
    }
  }, [onFilesSelected]);

  const handleFileInputChange = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      processFiles(e.target.files);
      // Reset input so same file can be selected again if needed
      e.target.value = null; 
    }
  };

  return (
    <div className="file-uploader-wrapper">
      <div 
        className={`dropzone ${isDragging ? 'dragging' : ''} ${uploading ? 'uploading' : ''}`}
        onDragEnter={handleDragIn}
        onDragLeave={handleDragOut}
        onDragOver={handleDrag}
        onDrop={handleDrop}
        onClick={() => !uploading && fileInputRef.current.click()}
      >
        <div className="dropzone-content">
          <span className="icon">📄+</span>
          {uploading ? (
            <p>Uploading files...</p>
          ) : (
            <p><strong>Click to browse</strong> or drag files here</p>
          )}
          <span className="sub-text">Allowed: {ALLOWED_FILE_TYPES.join(', ')}</span>
        </div>
      </div>
      
      {error && <div className="upload-error">{error.message || 'Error uploading file'}</div>}
      
      <input
        type="file"
        ref={fileInputRef}
        onChange={handleFileInputChange}
        style={{ display: 'none' }}
        multiple
        accept={ALLOWED_FILE_TYPES.join(',')}
      />
    </div>
  );
};

export default FileUploader;
