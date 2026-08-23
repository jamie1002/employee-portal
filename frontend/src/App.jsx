import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext.jsx';
import { ColdStartBanner } from './components/ColdStartBanner.jsx';
import { AppRoutes } from './routes.jsx';

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ColdStartBanner />
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
