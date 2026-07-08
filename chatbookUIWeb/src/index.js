import React from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
import App from './App';
import reportWebVitals from './reportWebVitals';
import { BrowserRouter } from 'react-router-dom';
import { BookProvider } from './components/contexts/BookContext';
import { PdfProvider } from './components/contexts/PdfContext';
import { ImageAndTextProvider } from './components/contexts/ImageAndTextContext';
import { GoogleOAuthProvider } from '@react-oauth/google';
import Authcontext from './components/contexts/Authcontext';

const root = ReactDOM.createRoot(document.getElementById('root'));
const clientId = process.env.REACT_APP_GOOGLE_CLIENT_ID;
root.render(
  <GoogleOAuthProvider clientId={clientId}>
    <Authcontext>
      <BrowserRouter>
        <ImageAndTextProvider>
          <BookProvider>
            <PdfProvider>
              <React.StrictMode>
                <App />
              </React.StrictMode>
            </PdfProvider>
          </BookProvider>
        </ImageAndTextProvider>
      </BrowserRouter>
    </Authcontext>
  </GoogleOAuthProvider>
);

// If you want to start measuring performance in your app, pass a function
// to log results (for example: reportWebVitals(console.log))
// or send to an analytics endpoint. Learn more: https://bit.ly/CRA-vitals
reportWebVitals();
