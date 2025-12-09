import { useState } from 'react';
import { AppProvider, useAppContext } from '@/context/AppContext';
import { ToastProvider } from '@/components/common/Toast';
import { Layout } from '@/components/layout/Layout';
import { Loading } from '@/components/common/Loading';
import { Dashboard } from '@/pages/Dashboard';
import { ResumeUpload } from '@/pages/ResumeUpload';
import JobSearch from '@/pages/JobSearch';
import { Optimize } from '@/pages/Optimize';
import { Applications } from '@/pages/Applications';
import { Settings } from '@/pages/Settings';
import { Modal } from '@/components/common/Modal';
import { Input } from '@/components/common/Input';
import { Button } from '@/components/common/Button';
import { createUser, lookupUser } from '@/services/api';

function AuthModal({ open, onClose }) {
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const { login } = useAppContext();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!email.trim()) {
      setError('Please enter your email');
      return;
    }

    setLoading(true);
    setError('');
    try {
      try {
        // Try to create a new user
        const user = await createUser({ email });
        if (user && user.id) {
          login(user);
          onClose();
        } else {
          setError('Authentication failed. Please check your network or contact support.');
          console.error("Authentication failed: API did not return user ID:", user);
        }
      } catch (err) {
        // If user already exists, fall back to lookup + login (idempotent signup)
        if (err.message && err.message.toLowerCase().includes('user with this email already exists')) {
          const found = await lookupUser(email);
          login(found);
          onClose();
        } else {
          throw err;
        }
      }
    } catch (err) {
      // API call failed entirely (400, 500 status)
      setError(err.message || 'Failed to authenticate/create account');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title="Sign In / Create Account">
      <p className="text-muted-foreground mb-4">
        Enter your email to get started. We'll create an account for you if one doesn't exist.
      </p>
      <form onSubmit={handleSubmit} className="space-y-4">
        <Input
          label="Email Address"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
          error={error}
        />
        <Button type="submit" className="w-full" disabled={loading}>
          {loading ? 'Please wait...' : 'Continue'}
        </Button>
      </form>
    </Modal>
  );
}

function AppContent() {
  const { isAuthed, isLoading } = useAppContext(); // Get isAuthed for conditional rendering
  const [activePage, setActivePage] = useState('dashboard');
  const [showAuth, setShowAuth] = useState(false);

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background">
        <Loading size="lg" text="Loading..." />
      </div>
    );
  }
  
  // Conditionally show AuthModal if not authenticated and it hasn't been shown yet
  // If user is not authed, force them to the dashboard or show the auth modal immediately
  // NOTE: If you always want the user to be forced to sign in on startup,
  // uncomment the line below:
  // if (!isAuthed && !showAuth) setShowAuth(true);


  const renderPage = () => {
    // If not authenticated, we should probably only show the dashboard/landing page
    if (!isAuthed) {
        // If the user isn't authenticated, prompt them to sign in.
        return <Dashboard onNavigate={setActivePage} onShowAuth={() => setShowAuth(true)} />;
    }
    
    // Once authenticated, render the active page
    switch (activePage) {
      case 'dashboard':
        return <Dashboard onNavigate={setActivePage} />;
      case 'resume':
        return <ResumeUpload />;
      case 'jobs':
        return <JobSearch />;
      case 'optimize':
        return <Optimize />;
      case 'applications':
        return <Applications />;
      case 'settings':
        return <Settings />;
      default:
        return <Dashboard onNavigate={setActivePage} />;
    }
  };

  return (
    <>
      <Layout
        activePage={activePage}
        onChangePage={setActivePage}
        onShowAuth={() => setShowAuth(true)}
        isAuthed={isAuthed} // Pass auth state to layout for sign-in button logic
      >
        {renderPage()}
      </Layout>
      <AuthModal 
        open={showAuth || !isAuthed} // Keep the modal open if user is not authed
        onClose={() => setShowAuth(false)} 
      />
    </>
  );
}

export default function App() {
  return (
    <AppProvider>
      <ToastProvider>
        <AppContent />
      </ToastProvider>
    </AppProvider>
  );
}