import { StrictMode } from 'react';
import { LazyMotion, domAnimation } from 'motion/react';
import { createRoot } from 'react-dom/client';
import { StoreProvider } from './lib/store.jsx';
import App from './App.jsx';
import './styles.css';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <LazyMotion features={domAnimation} strict>
      <StoreProvider>
        <App />
      </StoreProvider>
    </LazyMotion>
  </StrictMode>
);
