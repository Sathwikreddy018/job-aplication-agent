import { Header } from './Header';
import { Sidebar, MobileNav } from './Sidebar';

export function Layout({ children, activePage, onChangePage, onShowAuth }) {
  return (
    <div className="min-h-screen bg-background">
      <Header onShowAuth={onShowAuth} />
      <div className="flex">
        <Sidebar activePage={activePage} onChangePage={onChangePage} />
        <main className="flex-1 p-4 lg:p-6 pb-24 lg:pb-6 min-h-[calc(100vh-4rem)]">
          <div className="animate-fade-in">{children}</div>
        </main>
      </div>
      <MobileNav activePage={activePage} onChangePage={onChangePage} />
    </div>
  );
}
