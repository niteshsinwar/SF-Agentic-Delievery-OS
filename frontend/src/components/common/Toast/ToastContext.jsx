import React, { createContext, useContext, useState, useCallback } from 'react';
import Toast from './Toast';
import ConfirmDialog from './ConfirmDialog';
import './ToastContainer.css';

const ToastContext = createContext(null);

let toastId = 0;

/**
 * Toast Provider - Myridius Enterprise Theme
 *
 * Provides toast notifications and confirm dialogs throughout the app.
 *
 * Usage:
 *   const { toast, confirm } = useToast();
 *   toast.success('Deployment successful!');
 *   toast.error('Something went wrong');
 *   toast.warning('Are you sure?');
 *   toast.info('Processing...');
 *
 *   const confirmed = await confirm({
 *     title: 'Confirm Action',
 *     message: 'Are you sure you want to proceed?',
 *     confirmText: 'Yes, proceed',
 *     cancelText: 'Cancel',
 *     variant: 'danger' // 'danger' | 'warning' | 'primary'
 *   });
 */
export const ToastProvider = ({ children }) => {
  const [toasts, setToasts] = useState([]);
  const [confirmState, setConfirmState] = useState(null);

  const addToast = useCallback((message, variant = 'info', options = {}) => {
    const id = ++toastId;
    const newToast = {
      id,
      message,
      variant,
      duration: options.duration ?? 5000,
      action: options.action,
      actionLabel: options.actionLabel
    };
    setToasts(prev => [...prev, newToast]);
    return id;
  }, []);

  const removeToast = useCallback((id) => {
    setToasts(prev => prev.filter(t => t.id !== id));
  }, []);

  const toast = {
    success: (message, options) => addToast(message, 'success', options),
    error: (message, options) => addToast(message, 'error', { duration: 8000, ...options }),
    warning: (message, options) => addToast(message, 'warning', options),
    info: (message, options) => addToast(message, 'info', options),
    dismiss: removeToast,
    dismissAll: () => setToasts([])
  };

  const confirm = useCallback((options) => {
    return new Promise((resolve) => {
      setConfirmState({
        ...options,
        onConfirm: () => {
          setConfirmState(null);
          resolve(true);
        },
        onCancel: () => {
          setConfirmState(null);
          resolve(false);
        }
      });
    });
  }, []);

  return (
    <ToastContext.Provider value={{ toast, confirm }}>
      {children}

      {/* Toast Container */}
      <div className="toast-container" role="region" aria-live="polite" aria-label="Notifications">
        {toasts.map(t => (
          <Toast
            key={t.id}
            id={t.id}
            message={t.message}
            variant={t.variant}
            duration={t.duration}
            onDismiss={removeToast}
            action={t.action}
            actionLabel={t.actionLabel}
          />
        ))}
      </div>

      {/* Confirm Dialog */}
      {confirmState && (
        <ConfirmDialog
          isOpen={true}
          title={confirmState.title}
          message={confirmState.message}
          confirmText={confirmState.confirmText}
          cancelText={confirmState.cancelText}
          variant={confirmState.variant}
          onConfirm={confirmState.onConfirm}
          onCancel={confirmState.onCancel}
        />
      )}
    </ToastContext.Provider>
  );
};

export const useToast = () => {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error('useToast must be used within a ToastProvider');
  }
  return context;
};

export default ToastProvider;
