import React, {
  useContext,
  useState,
  useRef,
  useEffect,
  useCallback,
} from "react";
import "./ShowBook.css";
import { Worker, Viewer } from "@react-pdf-viewer/core";
import { defaultLayoutPlugin } from "@react-pdf-viewer/default-layout";
import { BookContext } from "./contexts/BookContext";
import { searchPlugin } from "@react-pdf-viewer/search";
import html2canvas from "html2canvas";
import { PdfContext } from "./contexts/PdfContext";
import { ImageAndTextContext } from "./contexts/ImageAndTextContext";
import "@react-pdf-viewer/core/lib/styles/index.css";
import "@react-pdf-viewer/default-layout/lib/styles/index.css";
import selectareaicon from "../assets/image/selectareaicon.png";
import { ReactComponent as CloseSidebarIcon } from "./icons/sidebarIcon.svg";
import { ReactComponent as CloseIcon } from "./icons/close.svg";
import userImage from "../assets/image/user.png";
import { Link, useNavigate } from "react-router-dom";
import ReadmyBookLogo from "./icons/logo.png";

const pdfjsVersion = process.env.REACT_APP_PDFDISK_VERSION;

function ShowBook({ setSidebarVisibility, sidebarVisibility }) {
  const { pdfFile, pdfError } = useContext(PdfContext);

  const { setSelectedTextInput, setSelectedImage, setSelectedInputOnly } =
    useContext(ImageAndTextContext);
    const { selectedBook, setSelectedBook } = useContext(BookContext);
  // const [selectedAreaImage, setSelectedAreaImage] = useState(null);
  const [isSelecting, setIsSelecting] = useState(false);
  const [selectionRect, setSelectionRect] = useState(null);
  const [showBorder, setShowBorder] = useState(false); // New state for border visibility
  const pdfViewerRef = useRef();
  const selectionStartRef = useRef(null);
  const selectionDivRef = useRef(null);
  const [selectedText, setSelectedText] = useState("");
  const [currentPage, setCurrentPage] = useState(0);
  const [contextMenuVisible, setContextMenuVisible] = useState(false);
  const [contextMenuPosition, setContextMenuPosition] = useState({
    x: 0,
    y: 0,
  });
  
  const [showSubscriptionModal, setShowSubscriptionModal] = useState(false);
  const navigate = useNavigate();
  const login = localStorage.getItem("userDetails");
  // const [resultTitle, setResultTitle] = useState('');
  // const [resultText, setResultText] = useState('');
  // const [Input, setInput] = useState('');
  // const defaultLayoutPluginInstance = defaultLayoutPlugin({
  //   sidebarTabs: (defaultTabs) => [],

  // });

  // useEffect(() => {
  //   const checkPageInterval = setInterval(() => {
  //     if (currentPage > 4) {
  //       setShowSubscriptionModal(true);
  //     } else {
  //       setShowSubscriptionModal(false);
  //     }
  //   }, 10000); // Checks every second

  //   // Clear the interval when the component unmounts
  //   return () => clearInterval(checkPageInterval);
  // }, []);

  const renderToolbar = (Toolbar) => (
    <Toolbar>
      {(slots) => {
        const {
          CurrentPageInput,
          GoToNextPage,
          GoToPreviousPage,
          NumberOfPages,
          ShowSearchPopover,
          Zoom,
          ZoomIn,
          ZoomOut,
        } = slots;

        return (
          <>
            <div className="px-2 hidden md:block">
              <button
                className="flex items-center justify-center w-8 h-8 rounded-full bg-gray-500 text-white hover:bg-gray-600 focus:outline-none focus:ring-2 focus:ring-black-400"
                onClick={() => setSidebarVisibility(!sidebarVisibility)}
              >
                {sidebarVisibility ? (
                  <CloseIcon />
                ) : (
                  <CloseSidebarIcon className="w-6 h-6" />
                )}
              </button>
            </div>

            <div className="flex flex-wrap items-center w-full relative">
              <div className="px-2">
                <ShowSearchPopover />
              </div>

              {/* Zoom Controls */}
              <div className="absolute left-[200px] flex items-center px-2">
                <ZoomOut />
                <Zoom />
                <ZoomIn />
              </div>

              {/* Pagination Controls */}
              <div className="absolute left-9 flex items-center px-2">
                <GoToPreviousPage />
                <CurrentPageInput
                  className="mx-2"
                  pageNumber="5"
                  // onChange={(e) => {
                  //   console.log("v", e.target.value)
                  //   setCurrentPage(Number(e.target.value))}} // Update current page on change
                />
                <span>/</span>
                <NumberOfPages className="mx-2" />
                <GoToNextPage />
              </div>

              <div
                style={{
                  height: "40px",
                  width: "40px",
                  cursor: "pointer",
                  justifyContent: "center",
                  alignItems: "center",
                  display: "flex",
                  position: "absolute",
                  right: "29px",
                  paddingBottom: 8,
                  zIndex: 1,
                }}
                onClick={toggleSelectionMode}
                // onTouchStart={toggleSelectionMode}
              >
                <img
                  src={selectareaicon}
                  style={{ height: "20px", width: "20px" }}
                  alt="drag and drop icon"
                />
              </div>
            </div>
          </>
        );
      }}
    </Toolbar>
  );

  const defaultLayoutPluginInstance = defaultLayoutPlugin({
    renderToolbar,
    sidebarTabs: (defaultTabs) => [],
  });

  const searchPluginInstance = searchPlugin();

  const handleTextSelect = useCallback((e) => {
    e.preventDefault(); // Prevent default context menu

    const selection = window.getSelection();
    const selectedText = selection.toString().trim();

    if (selectedText) {
      const range = selection.getRangeAt(0);
      const rect = range.getBoundingClientRect();
      const clientRect = pdfViewerRef.current.getBoundingClientRect();
      setSelectedText(selectedText);
      setContextMenuPosition({
        x: rect.left - clientRect.left,
        y: rect.top - 50,
      }); // Adjust y-position to show above
      setContextMenuVisible(true);
    } else {
      setContextMenuVisible(false); // Hide context menu if no text is selected
    }
  }, []);

  const handleMouseDown = useCallback(
    (e) => {
      if (!isSelecting) return;

      e.preventDefault(); // Prevent default text selection`

      // Check if touch event or mouse event
      const touch = e.touches ? e.touches[0] : e;
      const rect = pdfViewerRef.current.getBoundingClientRect();

      selectionStartRef.current = {
        x: touch.clientX - rect.left,
        y: touch.clientY - rect.top,
      };
    },
    [isSelecting, pdfViewerRef, selectionStartRef]
  );

  const handleMouseMove = useCallback(
    (e) => {
      if (!isSelecting || !selectionStartRef.current) return;

      e.preventDefault(); // Prevent default text selection

      // Check if touch event or mouse event
      const touch = e.touches ? e.touches[0] : e;
      const rect = pdfViewerRef.current.getBoundingClientRect();
      const currentX = touch.clientX - rect.left;
      const currentY = touch.clientY - rect.top;
      const startX = selectionStartRef.current.x;
      const startY = selectionStartRef.current.y;

      setSelectionRect({
        left: Math.min(startX, currentX),
        top: Math.min(startY, currentY),
        width: Math.abs(currentX - startX),
        height: Math.abs(currentY - startY),
      });
    },
    [isSelecting, selectionStartRef, pdfViewerRef, setSelectionRect]
  );

  const handleMouseUp = useCallback(async () => {
    if (!isSelecting || !selectionStartRef.current || !selectionRect) return;

    selectionStartRef.current = null;
    setIsSelecting(false);

    // Hide the selection border before capturing the image
    if (selectionDivRef.current) {
      selectionDivRef.current.style.display = "none";
    }

    const pdfViewerElement = pdfViewerRef.current;
    const canvas = await html2canvas(pdfViewerElement, {
      x: selectionRect.left,
      y: selectionRect.top,
      width: selectionRect.width,
      height: selectionRect.height,
      scale: 2, // Increase the scale for better resolution
    });

    canvas.toBlob((blob) => {
      if (blob) {
        const fileName = `screenshot_${Date.now()}.png`;

        // Convert to base64
        const reader = new FileReader();
        reader.onloadend = () => {
          const base64Image = reader.result; // This is your base64 image

          setSelectedImage({
            Image: base64Image,
            imagepath: fileName,
            page: currentPage,
            sender: "user",
          });
        };

        reader.readAsDataURL(blob); // Convert blob to base64

        // Reset selection states
        setShowBorder(false);
        setIsSelecting(false);
        setSelectionRect(null);

        // Show the selection border again if needed
        if (selectionDivRef.current) {
          selectionDivRef.current.style.display = "block";
        }
      }
    }, "image/png");
  }, [isSelecting, selectionRect, currentPage, setSelectedImage]);

  useEffect(() => {
    document.addEventListener("mouseup", handleMouseUp);

    return () => {
      document.removeEventListener("mouseup", handleMouseUp);
    };
  }, [handleMouseUp]);

  const toggleSelectionMode = () => {
    setIsSelecting(!isSelecting);
    setSelectionRect(null);
    setShowBorder(!showBorder); // Toggle the border visibility
  };

  const handleOptionClick = (option) => {
    // setResultTitle(option);
    // setResultText(selectedText);
    setSelectedTextInput({ text: selectedText, sender: "user" });
    setContextMenuVisible(false);
  };

  const handleUserInput = () => {
    // setInput(selectedText)
    setSelectedInputOnly({ text: selectedText, sender: "user" });
    setContextMenuVisible(false);
  };




  const handlePageChange = (pageNumber) => {
    if (pageNumber > 50) {
      setShowSubscriptionModal(true); // Trigger subscription prompt
      if(!login && showSubscriptionModal){
        navigate('/login')
      }else{
        navigate('pricing',{ state: { selectedBook:selectedBook } })
      }
    } else {
      setCurrentPage(pageNumber);
    }
  };
  return (
    <div
      className={`px-3 w-full md:w-1/2 ${
        sidebarVisibility ? "lg:w-2/5" : "lg:w-1/2"
      }`}
    >
      <div className="viewer bg-gray-100 rounded-lg shadow-lg overflow-hidden">
        {pdfFile ? (
          <div
            style={{
              justifyContent: "space-between",
              flexDirection: "row",
              display: "flex",
              position: "relative",
            }}
          >
            <div
              style={{ position: "relative", height: "100vh" }}
              ref={pdfViewerRef}
              onMouseDown={handleMouseDown}
              onMouseMove={handleMouseMove}
              onMouseUpCapture={handleTextSelect}
              className={`${isSelecting ? `cursor-plus` : ""} w-full`}
            >
              <Worker
                workerUrl={`https://unpkg.com/pdfjs-dist@${pdfjsVersion}/build/pdf.worker.min.js`}
              >
                <Viewer
                  fileUrl={`${pdfFile}`}
                  onPageChange={(event) =>
                    handlePageChange(event.currentPage + 1)
                  }
                  plugins={[defaultLayoutPluginInstance, searchPluginInstance]}
                />
                :''
              </Worker>

              {showBorder && (
                <div
                  style={{
                    position: "absolute",
                    border: "2px solid blue",
                    left: 0,
                    top: 0,
                    width: "100%",
                    height: "100%",
                    pointerEvents: "none",
                    boxSizing: "border-box",
                  }}
                />
              )}

              {isSelecting && selectionRect && (
                <>
                  <div
                    ref={selectionDivRef}
                    style={{
                      position: "absolute",
                      border: "2px dotted blue",
                      left: selectionRect.left,
                      top: selectionRect.top,
                      width: selectionRect.width,
                      height: selectionRect.height,
                      pointerEvents: "none",
                    }}
                  />
                  <div
                    style={{
                      position: "absolute",
                      backgroundColor: "rgba(0, 0, 0, 0.5)",
                      left: 0,
                      top: 0,
                      width: "100%",
                      height: selectionRect.top,
                      pointerEvents: "none",
                    }}
                  />
                  <div
                    style={{
                      position: "absolute",
                      backgroundColor: "rgba(0, 0, 0, 0.5)",
                      left: 0,
                      top: selectionRect.top + selectionRect.height,
                      width: "100%",
                      height: `calc(100% - ${
                        selectionRect.top + selectionRect.height
                      }px)`,
                      pointerEvents: "none",
                    }}
                  />
                  <div
                    style={{
                      position: "absolute",
                      backgroundColor: "rgba(0, 0, 0, 0.5)",
                      left: 0,
                      top: selectionRect.top,
                      width: selectionRect.left,
                      height: selectionRect.height,
                      pointerEvents: "none",
                    }}
                  />
                  <div
                    style={{
                      position: "absolute",
                      backgroundColor: "rgba(0, 0, 0, 0.5)",
                      left: selectionRect.left + selectionRect.width,
                      top: selectionRect.top,
                      width: `calc(100% - ${
                        selectionRect.left + selectionRect.width
                      }px)`,
                      height: selectionRect.height,
                      pointerEvents: "none",
                    }}
                  />
                </>
              )}
            </div>
            <div>
              {/* {selectedAreaImage && (
            <div>
              <h3>Selected Area Image</h3>
              <img src={selectedAreaImage} alt="Selected Area" style={{ maxWidth: '90%', height: "200px", width: "500px" }} />
            </div>
          )} */}

              {contextMenuVisible && (
                <div
                  style={{
                    position: "absolute",
                    top: contextMenuPosition.y,
                    left: contextMenuPosition.x,
                    backgroundColor: "#252F35",
                    border: "1px solid #252F35",
                    borderRadius: "5px",
                    padding: "5px",
                    display: "flex",
                    alignItems: "center",
                    zIndex: 1000,
                  }}
                >
                  <button
                    onClick={() => handleOptionClick("Explain")}
                    style={{
                      backgroundColor: "#252F35",
                      color: "white",
                      border: "none",
                      borderRight: "1px solid white",
                      padding: "5px 10px",
                      margin: "0",
                      cursor: "pointer",
                      fontWeight: "bold",
                      position: "relative",
                      transition: "color 0.3s", // Smooth transition for color change
                    }}
                    onMouseOver={(e) =>
                      (e.currentTarget.style.color = "#1777FF")
                    }
                    onMouseOut={(e) => (e.currentTarget.style.color = "white")}
                  >
                    Explain
                  </button>
                  <button
                    onClick={() => handleOptionClick("Rewrite")}
                    style={{
                      backgroundColor: "#252F35",
                      color: "white",
                      border: "none",
                      borderRight: "1px solid white",
                      padding: "5px 10px",
                      margin: "0",
                      cursor: "pointer",
                      fontWeight: "bold",
                      position: "relative",
                      transition: "color 0.3s", // Smooth transition for color change
                    }}
                    onMouseOver={(e) =>
                      (e.currentTarget.style.color = "#1777FF")
                    }
                    onMouseOut={(e) => (e.currentTarget.style.color = "white")}
                  >
                    Rewrite
                  </button>
                  <button
                    onClick={() => handleOptionClick("Summarize")}
                    style={{
                      backgroundColor: "#252F35",
                      color: "white",
                      border: "none",
                      padding: "5px 10px",
                      borderLeft: "1px solid white",
                      margin: "0",
                      cursor: "pointer",
                      fontWeight: "bold",
                      position: "relative",
                      transition: "color 0.3s", // Smooth transition for color change
                    }}
                    onMouseOver={(e) =>
                      (e.currentTarget.style.color = "#1777FF")
                    }
                    onMouseOut={(e) => (e.currentTarget.style.color = "white")}
                  >
                    Summarize
                  </button>
                  <button
                    onClick={() => handleUserInput("InputText")} // Updated to reflect unique action
                    style={{
                      backgroundColor: "#252F35",
                      border: "none",
                      borderLeft: "1px solid white",
                      margin: "0",
                      cursor: "pointer",
                      fontWeight: "bold",
                      position: "relative",
                      paddingLeft: "10px",

                      color: "white",
                      transition: "filter 0.3s", // Smooth transition for image filter
                    }}
                    onMouseOver={(e) =>
                      (e.currentTarget.querySelector("img").style.filter =
                        "invert(33%) sepia(100%) saturate(1000%) hue-rotate(165deg) brightness(100%) contrast(100%)")
                    }
                    onMouseOut={(e) =>
                      (e.currentTarget.querySelector("img").style.filter =
                        "none")
                    }
                  >
                    <img
                      src="assets/image/down-right.png"
                      style={{
                        height: "20px",
                        width: "20px",
                        objectFit: "cover",
                        color: "white",
                      }}
                      alt="icon"
                    />
                  </button>
                </div>
              )}

              {/* {resultTitle && resultText && (
            <div style={{ height: "200px", width: "500px" }}>
              <h3>{resultTitle}</h3>
              <p>{resultText}</p>
            </div>
          )} */}

              {/* <form style={{margin:"50px"}}>
          <input type='text' onChange={(e)=>setInput(e.target.value)} value={Input}/> 
          <button type="submit">submit</button>
          </form> */}
            </div>
          </div>
        ) : (
          <div className="bg-white p-6 rounded-lg shadow-lg">
            <h1 className="text-2xl font-semibold text-gray-700">
              No Book Selected
            </h1>
          </div>
        )}
      </div>
    </div>
  );
}

export default ShowBook;
