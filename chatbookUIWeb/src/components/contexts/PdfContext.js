import React, { createContext, useState } from 'react';

export const PdfContext = createContext();

export const PdfProvider = ({ children }) => {
  const [pdfFile, setPdfFile] = useState(null);
  const [pdfError, setPdfError] = useState('');

  const selectPdfFile = (book) => {
    fetch(`${process.env.REACT_APP_BACKEND_URL}${book}`, {
      headers: {
        'ngrok-skip-browser-warning': 'true',
      },
    })
      .then(response => {
        if (response.ok) {
          return response.url;
        }
        throw new Error('Failed to fetch PDF');
      })
      .then(url => {
        setPdfFile(url);  
      })
      .catch(error => setPdfError('Failed to load the PDF file.'));
  };
  

  return (
    <PdfContext.Provider value={{ pdfFile, pdfError, selectPdfFile }}>
      {children}
    </PdfContext.Provider>
  );
};
