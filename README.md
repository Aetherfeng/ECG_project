# HF-ECG | P0
Local feasibility screen only. Use authorized MIMIC-IV v3.1 files. No patient data in Git.
Run python screen.py MIMIC_ROOT [record_list.csv] with DuckDB 2.0.1.
Output starts with distinct patients, admissions and ICU stays. Adult age is approximated from anchor year. First ICU is ranked before screening. Current admission ICD 428/I50 is retrospective. Prior HF requires a previous completed admission. Neither substitutes for chart adjudication.
At 12h require ongoing ICU stay and survival. Count inpatient deaths and first selected dialysis procedure starts within this ICU stay. No ESRD exclusion. Creatinine screen uses 50912/52546 in mg/dL and a rolling minimum in up to 48h of observed history starting 36h before ICU. Flag rises of 0.3 or 1.5-fold. Require pre/post tests, exclude observed early rise and early dialysis. Follow to ICU exit or hour 36. No urine, full baseline, competing event or availability validation. Not KDIGO incidence.
Optional ECG match uses subject and ICU window only. Validate time and linkage before modeling.
Run python smoke.py ECGFOUNDER_DIR CHECKPOINT [cpu|cuda] with trusted official 12-lead weights, PyTorch 2.7.1, NumPy and matplotlib. Upstream PKUDigitalHealth/ECGFounder revision 04edac702b61c91face519774ddcc0cd712fef23. Synthetic inputs only.

For P0 metadata QC use python screen.py MIMIC_ROOT record_list.csv machine_measurements.csv
The last two columns of each window summary count patients with at least one and at least two ECGs. Denominators change with ICU survival and stay duration. The 12h summary uses any ECG in the window. Aligned requires patient, study and timestamp agreement. Measurement flag also requires positive RR and ordered nonnegative QRS endpoints. No waveform quality assessment or model selection is implied. Keep conflicting timestamps out of time-sensitive features until adjudicated.

## Expanded feasibility analysis
Run from an empty, protected local folder outside Git. Scripts create restricted patient-level files in the working directory. Do not share them. Supply absolute paths. Python 3.11, DuckDB 2.0.1, numpy, pandas, sklearn and XGBoost 3.2.0.
1. Run audit.py MIMIC_ROOT then lab.py MIMIC_ROOT (expects expanded hosp/labevents.csv/labevents.csv).
2. Run clock.py DATABASE_PARENT (contains mimic3.1 and ECG CSVs). Exclude time conflicts. Admission association via ED registration or admission until ICU hour 12, closest ECG.
3. Run labels.py MIMIC_ROOT then check.py. Historical discharge HF coding only. Serum creatinine rise from prior 48h or 7d minima, not full KDIGO. Screen prior renal disease, procedure and CRRT signals, observed low urine volume. Limited monitoring does not prove absence. Labels follow the hospital stay up to landmark +24h. Case ascertainment and negative follow-up differ.
4. Run model.py and model.py --sensitivity. Exploratory stratified patient OOF only. Bootstrap conditions on predictions. No independent validation.
5. Pending authorized local WFDB files, embed.py UPSTREAM CHECKPOINT cuda LOCAL_ROOT expects files/ underneath LOCAL_ROOT. Requires wfdb and upstream dependencies. Follow with model.py --founder. Real waveform workflow has not been validated.

## E1–E3 repeated validation
Run repeated.py then summarize.py in the protected data folder holding the quality-filtered founder.npz (1103 unique studies), eligible.parquet, labs.parquet and chartevents.parquet. Set OMP_NUM_THREADS, OPENBLAS_NUM_THREADS and MKL_NUM_THREADS to 1. Tested with scikit-learn 1.9.1 and XGBoost 3.2.0. Keep repeated_private.csv local.
Five seeds starting at 20261222, five stratified folds per seed, three inner folds. Fixed tree settings. Training-only median imputation for logistic clinical features. Standardized embeddings, randomized PCA and scaled scores. E1 compares fixed dimensions. E2 chooses C by inner Brier loss for each penalty and feature set. E3 chooses the PCA dimension and L2 strength by ECG-only inner Brier loss, then chooses a convex weight by inner OOF Brier loss. Weight is the ECG share. No independent holdout.
summary.csv reports mean, sample SD and paired differences over five full OOF repeats. AP is average precision. A win is a strictly higher AUROC or AP, or lower Brier. L1/L2/EN fusion references the corresponding logistic clinical model. Other rows reference clinical XGBoost. Repeats are correlated.
