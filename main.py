import io
import pandas as pd
import matplotlib.pyplot as plt
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from typing import Optional

# Initialize the FastAPI application
app = FastAPI(
    title="Dataset Plotter API",
    description="Upload a CSV or Excel file and generate various plots.",
    version="1.0.0",
)

# Global variables to store the current DataFrame and filename.
# In a production application, you would use a more robust
# session-management or temporary storage solution for multi-user support.
current_dataframe: Optional[pd.DataFrame] = None
current_filename: Optional[str] = None

# HTML content for the main application page
html_content = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Dataset Plotter</title>
    <!-- Tailwind CSS for modern styling -->
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        /* Custom styles for the Inter font and overall layout */
        body {
            font-family: "Inter", sans-serif;
            display: flex;
            justify-content: center;
            align-items: flex-start; /* Align to the top, not center vertically */
            min-height: 100vh;
            background-color: #f0f4f8; /* Light gray background */
            padding: 2rem;
            box-sizing: border-box;
        }
        .container {
            background-color: #ffffff;
            padding: 2.5rem;
            border-radius: 12px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.1); /* Soft shadow */
            max-width: 900px;
            width: 100%;
            display: flex;
            flex-direction: column;
            gap: 2rem; /* Spacing between sections */
        }
        .form-section {
            display: flex;
            flex-direction: column;
            gap: 1.5rem;
        }
        .form-group {
            display: flex;
            flex-direction: column;
            gap: 0.5rem;
        }
        label {
            font-weight: 600;
            color: #334155; /* Darker gray for labels */
        }
        input[type="file"], input[type="text"], select {
            padding: 0.75rem 1rem;
            border: 1px solid #cbd5e1; /* Light gray border */
            border-radius: 8px; /* Rounded corners for inputs */
            font-size: 1rem;
            color: #475569;
            transition: all 0.2s ease-in-out; /* Smooth transitions for focus */
        }
        input[type="file"]:focus, input[type="text"]:focus, select:focus {
            border-color: #3b82f6; /* Blue border on focus */
            box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.25); /* Blue focus ring */
            outline: none;
        }
        button {
            background-color: #3b82f6; /* Blue button */
            color: white;
            padding: 0.8rem 1.5rem;
            border-radius: 8px;
            font-weight: 600;
            cursor: pointer;
            transition: background-color 0.2s ease-in-out, transform 0.1s ease-in-out;
            border: none;
        }
        button:hover {
            background-color: #2563eb; /* Darker blue on hover */
            transform: translateY(-1px); /* Slight lift on hover */
        }
        button:active {
            transform: translateY(0); /* Reset on click */
        }
        /* Styling for status messages */
        .message-box {
            background-color: #eff6ff; /* Light blue background */
            color: #1e40af; /* Dark blue text */
            padding: 1rem;
            border-radius: 8px;
            border: 1px solid #bfdbfe;
            font-size: 0.95rem;
        }
        .error-message {
            background-color: #fee2e2; /* Light red background */
            color: #991b1b; /* Dark red text */
            padding: 1rem;
            border-radius: 8px;
            border: 1px solid #ef4444;
            font-size: 0.95rem;
        }
        img {
            max-width: 100%;
            height: auto;
            border-radius: 8px;
            box-shadow: 0 5px 15px rgba(0, 0, 0, 0.08); /* Soft shadow for image */
            margin-top: 1rem;
        }
        .current-data-info {
            background-color: #f0f9ff; /* Very light blue background */
            padding: 1rem;
            border-radius: 8px;
            border: 1px solid #a7e1f8;
            color: #0c4a6e;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1 class="text-3xl font-extrabold text-center text-gray-800">Dataset Plotter</h1>

        <!-- Status message display area -->
        <div id="status-message" class="message-box hidden"></div>

        <!-- File Upload Section -->
        <div class="form-section">
            <h2 class="text-2xl font-semibold text-gray-700">Upload Your Dataset</h2>
            <form id="uploadForm" enctype="multipart/form-data" class="flex flex-col gap-4">
                <div class="form-group">
                    <label for="file">Choose CSV or Excel File:</label>
                    <input type="file" id="file" name="file" accept=".csv, .xlsx" required class="cursor-pointer">
                </div>
                <button type="submit">Upload File</button>
            </form>
            <div id="uploadResult" class="mt-4"></div>
        </div>

        <!-- Plot Generation Section (initially hidden) -->
        <div id="plotSection" class="form-section" style="display: none;">
            <h2 class="text-2xl font-semibold text-gray-700">Generate Your Plot</h2>
            <div id="currentDataInfo" class="current-data-info">
                <!-- Data file name and columns will be displayed here after upload -->
            </div>
            <form id="plotForm" class="flex flex-col gap-4">
                <div class="form-group">
                    <label for="plot_type">Plot Type:</label>
                    <select id="plot_type" name="plot_type" required>
                        <option value="scatter">Scatter Plot</option>
                        <option value="line">Line Plot</option>
                        <option value="bar">Bar Plot</option>
                    </select>
                </div>
                <div class="form-group">
                    <label for="x_col">X-axis Column Name:</label>
                    <input type="text" id="x_col" name="x_col" placeholder="e.g., column_a" required>
                </div>
                <div class="form-group">
                    <label for="y_col">Y-axis Column Name:</label>
                    <input type="text" id="y_col" name="y_col" placeholder="e.g., column_b" required>
                </div>
                <button type="submit">Generate Plot</button>
            </form>
        </div>

        <!-- Plot Display Section -->
        <div id="plotDisplay" class="mt-8 flex flex-col items-center">
            <h2 class="text-2xl font-semibold text-gray-700 mb-4">Your Generated Plot</h2>
            <img id="generatedPlot" src="" alt="Generated Plot" style="display: none;">
            <p id="plotPlaceholder" class="text-gray-500">Upload a dataset and generate a plot to see it here.</p>
        </div>
    </div>

    <script>
        // Get references to HTML elements
        const uploadForm = document.getElementById('uploadForm');
        const plotForm = document.getElementById('plotForm');
        const plotSection = document.getElementById('plotSection');
        const generatedPlot = document.getElementById('generatedPlot');
        const plotPlaceholder = document.getElementById('plotPlaceholder');
        const statusMessage = document.getElementById('status-message');
        const currentDataInfo = document.getElementById('currentDataInfo');
        let currentColumns = []; // Array to store column names after a successful upload

        /**
         * Displays a status message to the user.
         * @param {string} message The message to display.
         * @param {boolean} isError True if the message is an error, false otherwise.
         */
        function showMessage(message, isError = false) {
            statusMessage.textContent = message;
            statusMessage.classList.remove('hidden', 'message-box', 'error-message');
            statusMessage.classList.add(isError ? 'error-message' : 'message-box');
        }

        // Event listener for file upload form submission
        uploadForm.addEventListener('submit', async (e) => {
            e.preventDefault(); // Prevent default form submission behavior
            const formData = new FormData(uploadForm); // Create FormData object from the form
            showMessage('Uploading file...', false); // Show uploading status

            try {
                // Send the file to the FastAPI /upload-data endpoint
                const response = await fetch('/upload-data', {
                    method: 'POST',
                    body: formData,
                });

                const result = await response.json(); // Parse the JSON response

                if (response.ok) {
                    showMessage(result.message, false); // Show success message
                    currentColumns = result.columns; // Store column names
                    // Update current data information in the UI
                    currentDataInfo.innerHTML = `
                        <p><strong>Current Data:</strong> ${result.filename}</p>
                        <p><strong>Available Columns:</strong> ${currentColumns.join(', ')}</p>
                    `;
                    plotSection.style.display = 'flex'; // Show the plot generation section
                    // Clear previous plot if any
                    generatedPlot.style.display = 'none';
                    plotPlaceholder.style.display = 'block';
                    generatedPlot.src = ''; // Clear image source
                } else {
                    // Handle API errors
                    showMessage(`Error: ${result.detail}`, true);
                    plotSection.style.display = 'none'; // Hide plot section on error
                    generatedPlot.style.display = 'none';
                    plotPlaceholder.style.display = 'block';
                }
            } catch (error) {
                // Handle network or unexpected errors
                console.error('Upload error:', error);
                showMessage('An unexpected error occurred during file upload. Please try again.', true);
                plotSection.style.display = 'none';
                generatedPlot.style.display = 'none';
                plotPlaceholder.style.display = 'block';
            }
        });

        // Event listener for plot generation form submission
        plotForm.addEventListener('submit', async (e) => {
            e.preventDefault(); // Prevent default form submission behavior
            // Get selected plot type and column names
            const plotType = document.getElementById('plot_type').value;
            const xCol = document.getElementById('x_col').value;
            const yCol = document.getElementById('y_col').value;

            // Client-side validation: Check if selected columns exist in the uploaded data
            if (!currentColumns.includes(xCol) || !currentColumns.includes(yCol)) {
                showMessage(`Error: X-axis or Y-axis column not found in the uploaded data. Available columns: ${currentColumns.join(', ')}`, true);
                return; // Stop execution if validation fails
            }

            showMessage('Generating plot...', false); // Show plot generation status

            try {
                // Construct the URL for the /plot endpoint with query parameters
                // Add a timestamp to the URL to prevent browser caching of the image
                const plotUrl = `/plot?plot_type=${plotType}&x_col=${xCol}&y_col=${yCol}&_=${new Date().getTime()}`;
                generatedPlot.src = plotUrl; // Set the image source, which triggers the browser to fetch the new plot

                // Event handlers for image load and error
                generatedPlot.onload = () => {
                    generatedPlot.style.display = 'block'; // Show the image
                    plotPlaceholder.style.display = 'none'; // Hide the placeholder text
                    showMessage('Plot generated successfully!', false); // Show success message
                };

                generatedPlot.onerror = () => {
                    generatedPlot.style.display = 'none'; // Hide the image on error
                    plotPlaceholder.style.display = 'block'; // Show the placeholder text
                    showMessage('Error: Could not load the plot. Please check column names or plot parameters.', true);
                };

            } catch (error) {
                // Handle network or unexpected errors
                console.error('Plot generation error:', error);
                showMessage('An unexpected error occurred during plot generation. Please try again.', true);
                generatedPlot.style.display = 'none';
                plotPlaceholder.style.display = 'block';
            }
        });
    </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse, summary="Display the main application page")
async def read_root():
    """
    Serves the main HTML page for uploading datasets and generating plots.
    This is the entry point for the web application.
    """
    return HTMLResponse(content=html_content)

@app.post("/upload-data", summary="Upload a CSV or Excel dataset")
async def upload_data(file: UploadFile = File(...)):
    """
    Uploads a CSV or Excel file, processes it into a Pandas DataFrame,
    and makes it available for plotting.

    - **file**: The CSV or Excel file (`.csv` or `.xlsx`) to upload.
    Returns:
        A JSON object with a success message, the filename, and a list of
        column names from the uploaded dataset.
    """
    global current_dataframe
    global current_filename

    # Validate if a file was actually uploaded
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file uploaded. Please select a file.")

    # Determine file extension and validate
    file_extension = file.filename.split(".")[-1].lower()
    if file_extension not in ["csv", "xlsx"]:
        raise HTTPException(status_code=400, detail="Unsupported file type. Please upload a CSV or XLSX file.")

    try:
        # Read the uploaded file content into an in-memory BytesIO buffer
        contents = await file.read()
        buffer = io.BytesIO(contents)

        # Read the buffer into a Pandas DataFrame based on file type
        if file_extension == "csv":
            current_dataframe = pd.read_csv(buffer)
        elif file_extension == "xlsx":
            current_dataframe = pd.read_excel(buffer)

        # Store filename and extract column names
        current_filename = file.filename
        columns = current_dataframe.columns.tolist()

        return {"message": f"File '{file.filename}' uploaded and processed successfully.", "filename": file.filename, "columns": columns}
    except Exception as e:
        # Catch any errors during file processing
        raise HTTPException(status_code=500, detail=f"Error processing file: {e}. Please ensure it's a valid CSV or Excel format.")

@app.get("/plot", response_class=StreamingResponse, summary="Generate a plot from the uploaded dataset")
async def generate_plot(plot_type: str, x_col: str, y_col: str):
    """
    Generates a plot (scatter, line, or bar) based on the uploaded dataset
    and specified column names. Returns the plot as a PNG image stream.

    - **plot_type**: The type of plot to generate ('scatter', 'line', 'bar').
    - **x_col**: The column name for the X-axis.
    - **y_col**: The column name for the Y-axis.
    Returns:
        A StreamingResponse containing the generated plot as a PNG image.
    """
    # Check if a dataset has been uploaded
    if current_dataframe is None:
        raise HTTPException(status_code=404, detail="No dataset uploaded yet. Please upload a file first on the main page.")

    df = current_dataframe

    # Validate if the specified columns exist in the DataFrame
    if x_col not in df.columns:
        raise HTTPException(status_code=400, detail=f"X-axis column '{x_col}' not found in the uploaded dataset.")
    if y_col not in df.columns:
        raise HTTPException(status_code=400, detail=f"Y-axis column '{y_col}' not found in the uploaded dataset.")

    try:
        # Create a new Matplotlib figure
        plt.figure(figsize=(10, 6)) # Set a default figure size for better readability and web display

        # Generate the plot based on the specified type
        if plot_type == "scatter":
            plt.scatter(df[x_col], df[y_col])
            plt.title(f"Scatter Plot of {y_col} vs {x_col}")
        elif plot_type == "line":
            plt.plot(df[x_col], df[y_col])
            plt.title(f"Line Plot of {y_col} over {x_col}")
        elif plot_type == "bar":
            # For bar plots, ensure x_col is suitable for categorical data or grouped numerical data.
            # This is a simple bar plot; more complex scenarios might require aggregation.
            plt.bar(df[x_col], df[y_col])
            plt.title(f"Bar Plot of {y_col} by {x_col}")
        else:
            raise HTTPException(status_code=400, detail="Invalid plot_type. Supported types are 'scatter', 'line', 'bar'.")

        # Add labels and a grid for better readability
        plt.xlabel(x_col)
        plt.ylabel(y_col)
        plt.grid(True)
        plt.tight_layout() # Adjust layout to prevent labels from overlapping

        # Save the generated plot to an in-memory BytesIO buffer as a PNG image
        buf = io.BytesIO()
        plt.savefig(buf, format="png")
        buf.seek(0) # Reset buffer's position to the beginning
        plt.close() # Close the plot to free up memory (important for server applications)

        # Return the image buffer as a StreamingResponse with the appropriate media type
        return StreamingResponse(buf, media_type="image/png")
    except Exception as e:
        # Ensure the plot is closed even if an error occurs during generation
        plt.close()
        raise HTTPException(status_code=500, detail=f"Error generating plot: {e}. Please check your data and column types.")