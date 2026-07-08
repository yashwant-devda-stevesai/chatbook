import React, { createContext, useState } from 'react';

export const ImageAndTextContext = createContext();

export const ImageAndTextProvider = ({ children }) => {
  const [selectedImage, setSelectedImage] = useState({ Image: null, sender: "user" });
  const [selectedTextInput, setSelectedTextInput] = useState({ text:"", sender: "user" });
  const [selectedInputOnly, setSelectedInputOnly] = useState({ text:"", sender: "user" });
  return (
    <ImageAndTextContext.Provider value={{ selectedImage,setSelectedImage, selectedTextInput, setSelectedTextInput,selectedInputOnly,setSelectedInputOnly}}>
      {children}
    </ImageAndTextContext.Provider>
  );
};
