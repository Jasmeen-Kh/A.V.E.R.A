# A.V.E.R.A  (Actuarial Validation & Evaluation Reviewing Agent)

An agentic AI system designed to assess data quality and ensure that datasets are suitable for further processing in Claims and Reserving.

The agent is powered by the Gemini LLM.

It consists of multiple specialized agents that work together to identify data quality issues, including missing values, negative values, and anomalies.

The system aims to ensure that the dataset meets the required quality standards and is fit for use in further actuarial modelling and analysis.




# Dataset Used
Building the Agent: The PP Auto dataset was obtained from the CAS website.

https://www.casact.org/sites/default/files/2026-03/ppauto_pos98-07%20%281%29.csv

Testing the Agent: The testing dataset was created by introducing deliberate corruptions into the original dataset. All modifications have been documented to verify the agent's results.

https://colab.research.google.com/drive/1PHuA3iDkzhPOp_1YZ8hxEORg38R4RWWn#scrollTo=9tMB8Ij-fXwT


# Scope of the Agent
The agent will not be able to work with datasets that have a different schema from the original dataset.

The column names of the original dataset are:

['GRCODE', 'GRNAME', 'AccidentYear', 'DevelopmentYear', 'DevelopmentLag', 'IncurredLosses', 'CumPaidLoss', 'BulkLoss', 'EarnedPremDIR', 'EarnedPremCeded', 'EarnedPremNet', 'Single', 'PostedReserves2007']
