import { AppShell, CommandPalette, SignInModal } from '../components/layout/AppShell';
import { AnalyticsPage } from '../pages/Analytics/AnalyticsPage';
import { AuditAdminPage } from '../pages/Audit/AuditAdminPage';
import { BatchesPage } from '../pages/Batches/BatchesPage';
import { CasesPage } from '../pages/Cases/CasesPage';
import { AliasesPage } from '../pages/Proposals/AliasesPage';
import { RulesPage } from '../pages/Rules/RulesPage';
import { WorkbenchProvider, useWorkbench } from './providers';

function ActiveScreen() {
  const { activeTab, appState } = useWorkbench();

  switch (activeTab) {
    case 'batches':
      return <BatchesPage key={appState?.actor?.staff_id} />;
    case 'analytics':
      return <AnalyticsPage />;
    case 'rules':
      return <RulesPage />;
    case 'aliases':
      return <AliasesPage />;
    case 'admin':
      return <AuditAdminPage />;
    case 'cases':
    default:
      return <CasesPage />;
  }
}

export function App() {
  return (
    <WorkbenchProvider>
      <AppShell>
        <ActiveScreen />
      </AppShell>
      <SignInModal />
      <CommandPalette />
    </WorkbenchProvider>
  );
}
