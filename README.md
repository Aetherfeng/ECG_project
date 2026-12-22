# HF-ECG | P0
Local feasibility screen only. Use authorized MIMIC-IV v3.1 files. No patient data in Git.
Run python screen.py MIMIC_ROOT [record_list.csv] with DuckDB 2.0.1.
Output starts with distinct patients, admissions and ICU stays. Adult age is approximated from anchor year. First ICU is ranked before screening. Current admission ICD 428/I50 is retrospective. Prior HF requires a previous completed admission. Neither substitutes for chart adjudication.
At 12h require ongoing ICU stay and survival. Count inpatient deaths and first selected dialysis procedure starts within this ICU stay. No ESRD exclusion. Creatinine screen uses 50912/52546 in mg/dL and a rolling minimum in up to 48h of observed history starting 36h before ICU. Flag rises of 0.3 or 1.5-fold. Require pre/post tests, exclude observed early rise and early dialysis. Follow to ICU exit or hour 36. No urine, full baseline, competing event or availability validation. Not KDIGO incidence.
Optional ECG match uses subject and ICU window only. Validate time and linkage before modeling.
Run python smoke.py ECGFOUNDER_DIR CHECKPOINT [cpu|cuda] with trusted official 12-lead weights, PyTorch 2.7.1, NumPy and matplotlib. Upstream PKUDigitalHealth/ECGFounder revision 04edac702b61c91face519774ddcc0cd712fef23. Synthetic inputs only.

For P0 metadata QC use python screen.py MIMIC_ROOT record_list.csv machine_measurements.csv
The last two columns of each window summary count patients with at least one and at least two ECGs. Denominators change with ICU survival and stay duration. The 12h summary uses any ECG in the window. Aligned requires patient, study and timestamp agreement. Measurement flag also requires positive RR and ordered nonnegative QRS endpoints. No waveform quality assessment or model selection is implied. Keep conflicting timestamps out of time-sensitive features until adjudicated.
