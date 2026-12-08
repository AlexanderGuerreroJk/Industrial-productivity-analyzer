# Industrial Productivity Analyzer

**Industrial Productivity Analyzer** is a Python-based application developed to analyze manufacturing productivity through production data processing, performance indicators, data visualization, and automated report generation.

The project was developed as part of a final academic assignment using an LLM-based coding agent (OpenAI Codex) to support software development, problem-solving, debugging, and code organization.

## 1. Project Overview

Manufacturing companies need to monitor production performance to identify inefficiencies, evaluate operational results, and support decision-making.

This project provides a simple tool that processes production data and generates productivity indicators to help users understand manufacturing performance.

The application uses sample synthetic production data, allowing users to test its functionalities without requiring confidential industrial information.

## 2. Project Objectives

The main objective is to develop a tool that simplifies the analysis of manufacturing productivity through Python automation and data visualization.

Specific objectives:

- Process and analyze manufacturing production data.
- Calculate key productivity and operational performance indicators.
- Identify production performance variations.
- Visualize results through interactive charts.
- Generate automated reports in Excel and PDF formats.
- Provide an accessible interface for analyzing production information.

## 3. Key Features

The application includes the following functionalities:

- **Data Processing:** Load and process sample manufacturing datasets.
- **Productivity Analysis:** Calculate production performance indicators.
- **Performance Monitoring:** Evaluate operational results using production data.
- **Data Visualization:** Display charts and graphical summaries.
- **Excel Report Generation:** Export analysis results to Excel.
- **PDF Report Generation:** Generate PDF reports containing relevant results.
- **Interactive Interface:** Access the analysis through a Streamlit application.

## 4. System Architecture

The project follows a modular architecture to separate the user interface, data processing, productivity calculations, and report generation.

```text
Industrial-productivity-analyzer/
│
├── data/
│   └── Sample production datasets
│
├── src/
│   ├── productivity.py
│   ├── quality.py
│   ├── recommendations.py
│   └── report_generator.py
│
├── tests/
│   ├── test_productivity.py
│   └── test_report_generator.py
│
├── app.py
├── requirements.txt
├── README.md
└── .gitignore
```

### Main Components

| Component | Description |
|---|---|
| `app.py` | Main Streamlit application and user interface. |
| `data/` | Sample input data for testing. |
| `src/` | Modules for data processing, productivity calculations, and reporting. |
| `tests/` | Automated tests to verify project functionality. |
| `requirements.txt` | List of required Python packages. |

### Technologies Used

- Python
- Pandas
- NumPy
- Matplotlib
- Streamlit
- Excel report generation libraries
- PDF report generation libraries
- Git and GitHub

## 5. Installation and Setup

### Requirements

- Python 3.10 or higher.
- Git.
- Visual Studio Code (recommended).

### Step 1. Clone the Repository

```bash
git clone https://github.com/AlexanderGuerreroJk/Industrial-productivity-analyzer.git
```

Navigate to the project directory:

```bash
cd Industrial-productivity-analyzer
```

### Step 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the environment on Windows:

```powershell
.venv\Scripts\activate
```

On macOS or Linux:

```bash
source .venv/bin/activate
```

### Step 3. Install Dependencies

```bash
pip install -r requirements.txt
```

## 6. Execution Instructions

Run the application using:

```bash
python -m streamlit run app.py
```

After execution, Streamlit provides a local URL in the terminal. Open that address in your web browser to access the application.

## 7. Sample Data

The repository includes sample synthetic manufacturing data in the `data/` directory.

These datasets allow users to test the application immediately without needing external databases or confidential company information.

The sample data represents production information used to demonstrate productivity analysis and operational performance calculations.

## 8. Testing

The project includes automated tests located in the `tests/` directory.

To execute the tests, install the testing dependency if it is not already included:

```bash
pip install pytest
```

Then run:

```bash
python -m pytest
```

The tests help verify the behavior of the project's calculation and processing modules.

## 9. Use of LLM-Based Coding Agent

OpenAI Codex was used as an LLM-based coding agent throughout the development process.

Its role was to support the development of the application, generate Python code, organize project modules, identify programming errors, and improve the implementation.

The development process involved the following activities:

1. Defining the project objectives and requirements.
2. Generating the initial project structure.
3. Developing productivity analysis modules.
4. Implementing data processing and visualization.
5. Integrating the modules into a Streamlit interface.
6. Reviewing generated code and correcting errors.
7. Executing tests and validating the application.
8. Preparing the project for publication on GitHub.

### Core Prompts Used During Development

The following examples summarize the main prompts used to guide Codex.

**Prompt 1 – Project Structure**

> Develop a Python project called Industrial Productivity Analyzer. Organize the application into separate modules for data processing, productivity calculations, visualization, and report generation. Use a modular and maintainable structure.

**Prompt 2 – Productivity Analysis**

> Develop Python functions using Pandas and NumPy to process manufacturing production data and calculate relevant productivity and operational performance indicators.

**Prompt 3 – Data Visualization**

> Create visualizations using Matplotlib to present manufacturing productivity results, production performance, and operational indicators.

**Prompt 4 – Streamlit Interface**

> Develop an interactive Streamlit application that allows users to load production data, execute productivity analysis, visualize results, and generate reports.

**Prompt 5 – Debugging and Testing**

> Review the project code, identify potential errors, correct problems in the calculation and data processing modules, and create automated tests using pytest to verify the main functionalities.

These prompts were refined during development according to the results obtained and the errors identified.

## 10. Debugging and Problem-Solving Process

During development, several implementation and environment issues were addressed with the assistance of Codex.

The debugging process included:

- Reviewing Python module imports and project structure.
- Checking package dependencies and installation.
- Resolving virtual environment activation issues on Windows.
- Installing and configuring pytest for automated testing.
- Executing tests to identify errors in the application.
- Verifying the Git configuration and repository connection.
- Testing the application execution through Streamlit.

The approach consisted of identifying the error, analyzing its cause, applying corrections, and executing the corresponding commands or tests again.

## 11. Final Results

The final result is a functional Python application designed to support manufacturing productivity analysis.

The application integrates:

- Production data processing.
- Productivity indicator calculations.
- Graphical visualization of results.
- Automated Excel and PDF report generation.
- An interactive Streamlit interface.

The project demonstrates how an LLM-based coding agent can support the development of a practical engineering tool, reducing repetitive programming tasks and assisting with debugging and software organization.

Application screenshots and presentation materials can be found in the repository.

## 12. Project Repository

**GitHub Repository:**

https://github.com/AlexanderGuerreroJk/Industrial-productivity-analyzer

## 13. Author

**Industrial Productivity Analyzer**

Academic Project – Industrial Engineering

Universidad Nacional de Ingeniería (UNI)

Developed with support from OpenAI Codex.

---
