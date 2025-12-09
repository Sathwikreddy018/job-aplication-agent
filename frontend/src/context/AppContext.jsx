// src/context/AppContext.jsx

import { createContext, useContext, useState, useEffect, useCallback } from 'react';

const AppContext = createContext(null);

const STORAGE_KEY = 'job_agent_user';

export function AppProvider({ children }) {
  const [user, setUserState] = useState(null);
  const [selectedResume, setSelectedResume] = useState(null);
  const [selectedJob, setSelectedJob] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  const isAuthed = !!user;

  // Load user from localStorage once
  useEffect(() => {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      if (stored) {
        const parsed = JSON.parse(stored);
        setUserState(parsed);
      }
    } catch (e) {
      console.error('Failed to load user from storage:', e);
    }
    setIsLoading(false);
  }, []);

  const logout = useCallback(() => {
    setUserState(null);
    setSelectedResume(null);
    setSelectedJob(null);
    localStorage.removeItem(STORAGE_KEY);
  }, []);

  const login = useCallback(
    (userData) => {
      // must contain id (UUID)
      if (userData && userData.id) {
        setUserState(userData);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(userData));
      } else {
        console.error('Login attempt failed: userData.id is missing');
        logout();
      }
    },
    [logout]
  );

  // Public setter for user
  const setUser = useCallback(
    (userData) => {
      if (userData) {
        login(userData);
      } else {
        logout();
      }
    },
    [login, logout]
  );

  const value = {
    user,
    isAuthed,
    isLoading,
    selectedResume,
    selectedJob,
    setUser,
    login,
    logout,
    setSelectedResume,
    setSelectedJob,
  };

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useAppContext() {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useAppContext must be used within an AppProvider');
  }
  return context;
}
