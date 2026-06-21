import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from scipy import stats
from statsmodels.stats.multitest import multipletests
import logging
from collections import defaultdict

logger = logging.getLogger(__name__)

KEGG_PATHWAYS: Dict[str, Dict] = {
    "hsa04110": {"name": "Cell cycle", "genes": ["CCND1", "CDK4", "CDK2", "E2F1", "RB1", "TP53"]},
    "hsa04010": {"name": "MAPK signaling pathway", "genes": ["MAPK1", "MAPK3", "RAF1", "BRAF", "KRAS", "EGFR"]},
    "hsa04012": {"name": "ErbB signaling pathway", "genes": ["EGFR", "ERBB2", "ERBB3", "ERBB4", "PIK3CA", "AKT1"]},
    "hsa04015": {"name": "Rap1 signaling pathway", "genes": ["RAP1A", "RAP1B", "BRAF", "MAPK1", "PIK3CA", "AKT1"]},
    "hsa04020": {"name": "Calcium signaling pathway", "genes": ["CALM1", "CAMK2A", "PRKCA", "PLCB1", "IP3R1"]},
    "hsa04024": {"name": "cGMP-PKG signaling pathway", "genes": ["PRKG1", "NPR1", "NPR2", "ADCY5", "ADCY6"]},
    "hsa04060": {"name": "Cytokine-cytokine receptor interaction", "genes": ["IL6", "TNF", "IFNG", "IL1B", "CXCL8"]},
    "hsa04062": {"name": "Chemokine signaling pathway", "genes": ["CXCR4", "CCR5", "CXCL12", "CCL2", "GNAI1"]},
    "hsa04071": {"name": "Sphingolipid signaling pathway", "genes": ["SPHK1", "SGPP1", "CERS2", "SMPD1", "AKT1"]},
    "hsa04072": {"name": "Phospholipase D signaling pathway", "genes": ["PLD1", "PLD2", "PIK3CA", "AKT1", "MAPK1"]},
    "hsa04115": {"name": "p53 signaling pathway", "genes": ["TP53", "MDM2", "CDKN1A", "BAX", "CASP3", "BBC3"]},
    "hsa04120": {"name": "Ubiquitin mediated proteolysis", "genes": ["UBE3A", "TRAF6", "MDM2", "SKP2", "FBXW7"]},
    "hsa04130": {"name": "SNARE interactions in vesicular transport", "genes": ["STX1A", "SNAP25", "VAMP2", "SYT1"]},
    "hsa04136": {"name": "Autophagy - other", "genes": ["ATG5", "ATG7", "BECN1", "LC3B", "SQSTM1"]},
    "hsa04140": {"name": "Regulation of autophagy", "genes": ["MTOR", "AKT1", "AMPK", "BECN1", "ATG5", "ULK1"]},
    "hsa04141": {"name": "Protein processing in endoplasmic reticulum", "genes": ["HSPA5", "HSP90B1", "DDIT3", "XBP1", "ATF4"]},
    "hsa04142": {"name": "Lysosome", "genes": ["CTSB", "CTSD", "LAMP1", "LAMP2", "MCOLN1"]},
    "hsa04144": {"name": "Endocytosis", "genes": ["AP2M1", "CLTC", "DAB2", "EGF", "EGFR"]},
    "hsa04145": {"name": "Phagosome", "genes": ["ITGAM", "FCGR1A", "CORO1A", "CTSB", "CTSD"]},
    "hsa04146": {"name": "Peroxisome", "genes": ["PEX5", "PEX14", "ACOX1", "CAT", "SOD1"]},
    "hsa04150": {"name": "mTOR signaling pathway", "genes": ["MTOR", "AKT1", "PIK3CA", "PTEN", "RPS6KB1", "4EBP1"]},
    "hsa04151": {"name": "PI3K-Akt signaling pathway", "genes": ["PIK3CA", "AKT1", "PTEN", "MTOR", "IGF1R", "EGFR"]},
    "hsa04152": {"name": "AMPK signaling pathway", "genes": ["PRKAA1", "PRKAA2", "STK11", "MTOR", "ACC", "ULK1"]},
    "hsa04160": {"name": "Long-term potentiation", "genes": ["GRIN1", "GRIN2A", "CAMK2A", "CREB1", "BDNF"]},
    "hsa04210": {"name": "Apoptosis", "genes": ["TP53", "BAX", "BCL2", "CASP3", "CASP9", "FAS"]},
    "hsa04213": {"name": "Longevity regulating pathway", "genes": ["FOXO3", "SIRT1", "IGF1R", "AKT1", "MTOR"]},
    "hsa04215": {"name": "Apoptosis - multiple species", "genes": ["TP53", "BAX", "BCL2", "CASP3", "CASP9"]},
    "hsa04310": {"name": "Wnt signaling pathway", "genes": ["CTNNB1", "WNT3A", "APC", "GSK3B", "TCF7L2", "AXIN2"]},
    "hsa04330": {"name": "Notch signaling pathway", "genes": ["NOTCH1", "NOTCH2", "JAG1", "DLL1", "HES1", "HEY1"]},
    "hsa04340": {"name": "Hedgehog signaling pathway", "genes": ["SHH", "PTCH1", "SMO", "GLI1", "GLI2", "GLI3"]},
    "hsa04350": {"name": "TGF-beta signaling pathway", "genes": ["TGFB1", "TGFBR1", "TGFBR2", "SMAD2", "SMAD3", "SMAD4"]},
    "hsa04370": {"name": "VEGF signaling pathway", "genes": ["VEGFA", "VEGFR2", "PIK3CA", "AKT1", "MAPK1", "HIF1A"]},
    "hsa04371": {"name": "Apelin signaling pathway", "genes": ["APLN", "APLNR", "PIK3CA", "AKT1", "MAPK1"]},
    "hsa04380": {"name": "Osteoclast differentiation", "genes": ["TNFSF11", "TNFRSF11A", "NFATC1", "CSF1R"]},
    "hsa04390": {"name": "Hippo signaling pathway", "genes": ["YAP1", "TAZ", "LATS1", "LATS2", "MST1", "MST2"]},
    "hsa04510": {"name": "Focal adhesion", "genes": ["ITGA5", "ITGB1", "FAK", "PIK3CA", "AKT1", "MAPK1"]},
    "hsa04512": {"name": "ECM-receptor interaction", "genes": ["ITGA1", "ITGB1", "COL1A1", "FN1", "CD44"]},
    "hsa04514": {"name": "Cell adhesion molecules", "genes": ["CDH1", "CDH2", "NCAM1", "ICAM1", "VCAM1"]},
    "hsa04520": {"name": "Adherens junction", "genes": ["CDH1", "CTNNB1", "JUP", "ACTB", "EGFR"]},
    "hsa04530": {"name": "Tight junction", "genes": ["OCLN", "CLDN1", "TJP1", "TJP2", "ACTB"]},
    "hsa04540": {"name": "Gap junction", "genes": ["GJA1", "GJB2", "GJC1", "PRKCA", "CAMK2A"]},
    "hsa04550": {"name": "Signaling pathways regulating pluripotency of stem cells", "genes": ["POU5F1", "SOX2", "NANOG", "KLF4", "MYC"]},
    "hsa04610": {"name": "Complement and coagulation cascades", "genes": ["C3", "C5", "F2", "F7", "F8", "F9"]},
    "hsa04611": {"name": "Platelet activation", "genes": ["ITGA2B", "ITGB3", "GP6", "PIK3CA", "AKT1"]},
    "hsa04612": {"name": "Antigen processing and presentation", "genes": ["HLA-A", "HLA-B", "HLA-DRA", "HLA-DRB1", "B2M"]},
    "hsa04613": {"name": "Natural killer cell mediated cytotoxicity", "genes": ["NKG2D", "NKp30", "NKp46", "FASLG", "PRF1"]},
    "hsa04614": {"name": "Renin-angiotensin system", "genes": ["AGT", "REN", "ACE", "AGTR1", "AGTR2"]},
    "hsa04620": {"name": "Toll-like receptor signaling pathway", "genes": ["TLR4", "TLR2", "MYD88", "NFKB1", "TNF", "IL6"]},
    "hsa04621": {"name": "NOD-like receptor signaling pathway", "genes": ["NLRP3", "NLRC4", "PYCARD", "CASP1", "IL1B"]},
    "hsa04622": {"name": "RIG-I-like receptor signaling pathway", "genes": ["DDX58", "IFIH1", "MAVS", "IRF3", "IFNB1"]},
    "hsa04623": {"name": "Cytosolic DNA-sensing pathway", "genes": ["CGAS", "STING", "TBK1", "IRF3", "IFNB1"]},
    "hsa04625": {"name": "C-type lectin receptor signaling pathway", "genes": ["CLEC7A", "DECTIN1", "SYK", "CARD9", "NFKB1"]},
    "hsa04630": {"name": "Jak-STAT signaling pathway", "genes": ["JAK1", "JAK2", "STAT1", "STAT3", "IL6", "IFNG"]},
    "hsa04640": {"name": "Hematopoietic cell lineage", "genes": ["CD34", "KIT", "GATA1", "PU1", "CEBPA"]},
    "hsa04650": {"name": "Natural killer cell mediated cytotoxicity", "genes": ["KIR2DL1", "KIR3DL1", "NKG2A", "NKG2D"]},
    "hsa04651": {"name": "T cell receptor signaling pathway", "genes": ["CD3D", "CD3E", "LCK", "ZAP70", "NFATC1", "IL2"]},
    "hsa04652": {"name": "B cell receptor signaling pathway", "genes": ["CD79A", "CD79B", "BLNK", "SYK", "BTK", "NFKB1"]},
    "hsa04657": {"name": "IL-17 signaling pathway", "genes": ["IL17A", "IL17RA", "ACT1", "TRAF6", "NFKB1", "IL6"]},
    "hsa04658": {"name": "TNF signaling pathway", "genes": ["TNF", "TNFR1", "RIPK1", "NFKB1", "CASP8", "MAPK1"]},
    "hsa04659": {"name": "Th17 cell differentiation", "genes": ["RORC", "RORA", "STAT3", "IL17A", "IL23R"]},
    "hsa04660": {"name": "T cell receptor signaling pathway", "genes": ["CD4", "CD8A", "TCR", "LCK", "ZAP70"]},
    "hsa04662": {"name": "B cell receptor signaling pathway", "genes": ["CD19", "CD20", "CD79A", "BLNK", "SYK"]},
    "hsa04664": {"name": "Fc epsilon RI signaling pathway", "genes": ["FCER1A", "FCER1B", "FCER1G", "SYK", "BTK"]},
    "hsa04666": {"name": "Fc gamma R-mediated phagocytosis", "genes": ["FCGR1A", "FCGR2A", "FCGR3A", "SYK", "PIK3CA"]},
    "hsa04668": {"name": "TNF signaling pathway", "genes": ["TNFRSF1A", "TNFRSF1B", "TRADD", "FADD", "CASP8"]},
    "hsa04710": {"name": "Circadian rhythm", "genes": ["CLOCK", "BMAL1", "PER1", "PER2", "PER3", "CRY1"]},
    "hsa04711": {"name": "Circadian rhythm - fly", "genes": ["CLOCK", "CYC", "PER", "TIM", "CRY"]},
    "hsa04713": {"name": "Circadian entrainment", "genes": ["PER1", "PER2", "CRY1", "CRY2", "CLOCK"]},
    "hsa04714": {"name": "Thermogenesis", "genes": ["UCP1", "UCP2", "UCP3", "PPARGC1A", "PRDM16"]},
    "hsa04720": {"name": "Long-term potentiation", "genes": ["GRIA1", "GRIA2", "GRIN1", "CAMK2A", "CREB1"]},
    "hsa04721": {"name": "Synaptic vesicle cycle", "genes": ["SYT1", "SNAP25", "STX1A", "VAMP2", "SYN1"]},
    "hsa04722": {"name": "Neurotrophin signaling pathway", "genes": ["NGF", "BDNF", "NTRK1", "NTRK2", "PIK3CA", "AKT1"]},
    "hsa04723": {"name": "Retrograde endocannabinoid signaling", "genes": ["CNR1", "CNR2", "FAAH", "MAGL", "DAGL"]},
    "hsa04724": {"name": "Glutamatergic synapse", "genes": ["GRIA1", "GRIN1", "SLC1A1", "SLC1A2", "GLS"]},
    "hsa04725": {"name": "Cholinergic synapse", "genes": ["CHRNA7", "CHRM1", "ACHE", "SLC5A7", "CHAT"]},
    "hsa04726": {"name": "Serotonergic synapse", "genes": ["HTR2A", "SLC6A4", "MAOA", "MAOB", "TPH1"]},
    "hsa04727": {"name": "GABAergic synapse", "genes": ["GABRA1", "GABRG2", "SLC6A1", "GAD1", "GAD2"]},
    "hsa04728": {"name": "Dopaminergic synapse", "genes": ["DRD1", "DRD2", "SLC6A3", "TH", "MAOA"]},
    "hsa04730": {"name": "Long-term depression", "genes": ["GRM1", "GRM5", "IP3R1", "PRKCA", "PPP3CA"]},
    "hsa04740": {"name": "Olfactory transduction", "genes": ["OR2W3", "OR1A1", "GNAL", "ADC3", "CNGA2"]},
    "hsa04742": {"name": "Taste transduction", "genes": ["TAS1R1", "TAS1R2", "TAS2R16", "GNAT3", "PLCβ2"]},
    "hsa04744": {"name": "Phototransduction", "genes": ["RHO", "OPN1SW", "GNAT1", "PDE6A", "CNGA1"]},
    "hsa04750": {"name": "Inflammatory mediator regulation of TRP channels", "genes": ["TRPV1", "TRPA1", "TRPM8", "PLCβ3", "PKC"]},
    "hsa04810": {"name": "Regulation of actin cytoskeleton", "genes": ["ACTB", "ARPC2", "WASL", "CDC42", "RAC1", "ROCK1"]},
    "hsa04813": {"name": "Endocytosis", "genes": ["AP2M1", "CLTC", "DAB2", "EGFR", "CBL"]},
    "hsa04820": {"name": "Vascular smooth muscle contraction", "genes": ["ACTA2", "MYH11", "CACNA1C", "PRKG1", "MYLK"]},
    "hsa04821": {"name": "Endocrine and other factor-regulated calcium reabsorption", "genes": ["PTH", "PTH1R", "TRPV5", "SLC8A1"]},
    "hsa04910": {"name": "Insulin signaling pathway", "genes": ["INS", "INSR", "IRS1", "PIK3CA", "AKT1", "GSK3B"]},
    "hsa04911": {"name": "Insulin secretion", "genes": ["INS", "KCNJ11", "ABCC8", "CACNA1C", "SLC2A2"]},
    "hsa04912": {"name": "GNRH signaling pathway", "genes": ["GNRH1", "GNRHR", "LHB", "FSHB", "EGR1"]},
    "hsa04913": {"name": "Ovarian steroidogenesis", "genes": ["CYP11A1", "CYP17A1", "HSD3B2", "CYP19A1"]},
    "hsa04914": {"name": "Progesterone-mediated oocyte maturation", "genes": ["PGR", "MPF", "MOS", "MAPK1", "CCNB1"]},
    "hsa04915": {"name": "Estrogen signaling pathway", "genes": ["ESR1", "ESR2", "GPER1", "PIK3CA", "AKT1"]},
    "hsa04916": {"name": "Melanogenesis", "genes": ["MC1R", "MITF", "TYR", "TYRP1", "DCT"]},
    "hsa04917": {"name": "Prolactin signaling pathway", "genes": ["PRL", "PRLR", "JAK2", "STAT5A", "STAT5B"]},
    "hsa04918": {"name": "Thyroid hormone synthesis", "genes": ["TPO", "TG", "SLC5A5", "TSHR", "DIO2"]},
    "hsa04919": {"name": "Thyroid hormone signaling pathway", "genes": ["THRA", "THRB", "SLC16A2", "DIO1", "DIO2"]},
    "hsa04920": {"name": "Adipocytokine signaling pathway", "genes": ["ADIPOQ", "LEP", "LEPR", "ADIPOR1", "ADIPOR2"]},
    "hsa04921": {"name": "Oxytocin signaling pathway", "genes": ["OXT", "OXTR", "CD38", "CAMK2A", "MAPK1"]},
    "hsa04922": {"name": "Glucagon signaling pathway", "genes": ["GCG", "GCGR", "ADCY1", "CREB1", "G6PC"]},
    "hsa04923": {"name": "Regulation of lipolysis in adipocytes", "genes": ["PLIN1", "PNPLA2", "LIPE", "ADRB3", "PRKACA"]},
    "hsa04924": {"name": "Renin secretion", "genes": ["REN", "AGT", "ACE", "AGTR1", "AVPR2"]},
    "hsa04925": {"name": "Aldosterone synthesis and secretion", "genes": ["CYP11B2", "CYP11B1", "HSD3B2", "AGTR1"]},
    "hsa04926": {"name": "Relaxin signaling pathway", "genes": ["RLN1", "RXFP1", "PIK3CA", "AKT1", "NOS3"]},
    "hsa04927": {"name": "Cortisol synthesis and secretion", "genes": ["CYP11B1", "CYP11A1", "HSD3B2", "MC2R"]},
    "hsa04928": {"name": "Parathyroid hormone synthesis, secretion and action", "genes": ["PTH", "PTH1R", "CASR", "VDR"]},
    "hsa04930": {"name": "Type I diabetes mellitus", "genes": ["INS", "GAD", "PTPN22", "HLA-DRB1", "CTLA4"]},
    "hsa04931": {"name": "Type II diabetes mellitus", "genes": ["TCF7L2", "PPARG", "KCNJ11", "ABCC8", "SLC30A8"]},
    "hsa04932": {"name": "Maturity onset diabetes of the young", "genes": ["HNF4A", "GCK", "HNF1A", "IPF1", "NEUROD1"]},
    "hsa04933": {"name": "AGE-RAGE signaling pathway in diabetic complications", "genes": ["AGER", "RAGE", "NFKB1", "TGFB1", "VEGFA"]},
    "hsa04934": {"name": "Cushing syndrome", "genes": ["CYP11B1", "CYP11A1", "HSD3B2", "MC2R", "CRH"]},
    "hsa04940": {"name": "Type I diabetes mellitus", "genes": ["IL2RA", "INS", "CTLA4", "PTPN22", "CD25"]},
}

REACTOME_PATHWAYS: Dict[str, Dict] = {
    "R-HSA-109581": {"name": "Apoptosis", "genes": ["TP53", "BAX", "BCL2", "CASP3", "CASP9", "FAS", "FADD"]},
    "R-HSA-1640170": {"name": "Cell Cycle", "genes": ["CCND1", "CDK4", "CDK2", "E2F1", "RB1", "MCM2", "MCM3"]},
    "R-HSA-165159": {"name": "MTOR signaling", "genes": ["MTOR", "AKT1", "PIK3CA", "PTEN", "RPS6KB1", "EIF4EBP1"]},
    "R-HSA-168256": {"name": "Immune System", "genes": ["IL6", "TNF", "IFNG", "IL1B", "NFKB1", "STAT1", "STAT3"]},
    "R-HSA-186797": {"name": "Signaling by EGFR", "genes": ["EGFR", "ERBB2", "GRB2", "SOS1", "RAF1", "MAPK1", "PIK3CA"]},
    "R-HSA-198725": {"name": "Hemostasis", "genes": ["F2", "F5", "F7", "F8", "F9", "F10", "PLG"]},
    "R-HSA-2029480": {"name": "GPCR ligand binding", "genes": ["ADRB2", "HRH1", "DRD2", "OPRM1", "CNR1", "HTR2A"]},
    "R-HSA-2029481": {"name": "GPCR downstream signaling", "genes": ["GNAS", "GNAQ", "GNAI1", "ADCY1", "PLCβ1", "PRKCA"]},
    "R-HSA-2029482": {"name": "Ion channel transport", "genes": ["SCN1A", "KCNH2", "CACNA1C", "CLCN1", "TRPV1"]},
    "R-HSA-2122947": {"name": "Metabolism of amino acids and derivatives", "genes": ["GLS", "GLUL", "IDH1", "IDH2", "GOT1", "GPT"]},
    "R-HSA-2122948": {"name": "Metabolism of carbohydrates", "genes": ["HK1", "GPI", "PFKM", "PKM", "LDHA", "PCK1"]},
    "R-HSA-2122949": {"name": "Metabolism of lipids", "genes": ["ACSL1", "CPT1A", "HMGCR", "HMGCS1", "FASN", "ACACA"]},
    "R-HSA-2122950": {"name": "Metabolism of nucleotides", "genes": ["RRM1", "RRM2", "TYMS", "DHFR", "TK1", "UMPK"]},
    "R-HSA-2122951": {"name": "Metabolism of vitamins and cofactors", "genes": ["MTHFR", "MTR", "DHFR", "SLC19A1", "ALDH1A1"]},
    "R-HSA-2122952": {"name": "Biological oxidations", "genes": ["SOD1", "SOD2", "CAT", "GPX1", "NOX1", "DUOX1"]},
    "R-HSA-2122953": {"name": "Xenobiotics metabolism", "genes": ["CYP3A4", "CYP2D6", "CYP2C9", "UGT1A1", "SULT1A1"]},
    "R-HSA-2122954": {"name": "Metabolism of proteins", "genes": ["PSMA1", "PSMB1", "UBE3A", "TRAF6", "ATG5", "ATG7"]},
    "R-HSA-2122955": {"name": "Post-translational protein modification", "genes": ["MAPK1", "AKT1", "SRC", "EGFR", "PKCA", "CAMK2A"]},
    "R-HSA-213008": {"name": "Gene expression (Transcription)", "genes": ["POLR2A", "POLR2B", "SP1", "TP53", "MYC", "JUN"]},
    "R-HSA-2132295": {"name": "mRNA Splicing", "genes": ["SNRNP70", "SNRPA", "U2AF1", "U2AF2", "SRSF1", "HNRNPA1"]},
    "R-HSA-2132296": {"name": "Processing of capped intron-containing pre-mRNA", "genes": ["EIF4E", "EIF4G1", "PABPC1", "CBP80", "CBP20"]},
    "R-HSA-213929": {"name": "DNA Replication", "genes": ["MCM2", "MCM3", "MCM4", "PCNA", "POLA1", "RFC1"]},
    "R-HSA-2142753": {"name": "DNA Repair", "genes": ["ATM", "ATR", "TP53", "BRCA1", "BRCA2", "XRCC4", "LIG4"]},
    "R-HSA-2142754": {"name": "DNA Double-Strand Break Repair", "genes": ["ATM", "MRE11", "RAD50", "NBS1", "BRCA2", "RAD51"]},
    "R-HSA-2142755": {"name": "Nucleotide Excision Repair", "genes": ["XPA", "XPC", "ERCC1", "ERCC2", "ERCC3", "LIG1"]},
    "R-HSA-2142756": {"name": "Mismatch Repair", "genes": ["MSH2", "MLH1", "PMS2", "MSH6", "EXO1", "LIG1"]},
    "R-HSA-2142757": {"name": "Base Excision Repair", "genes": ["OGG1", "APEX1", "POLB", "LIG3", "XRCC1", "PARP1"]},
    "R-HSA-2162157": {"name": "Meiosis", "genes": ["SMC1A", "SMC3", "REC8", "SYCP1", "SYCP2", "SYCP3"]},
    "R-HSA-2168880": {"name": "Sumoylation", "genes": ["SAE1", "SAE2", "UBA2", "SUMO1", "SUMO2", "PIAS1"]},
    "R-HSA-2168881": {"name": "Ubiquitination", "genes": ["UBE1", "UBE2D1", "UBE2D2", "MARCH5", "TRIM25"]},
    "R-HSA-2173788": {"name": "Regulation of TP53 Activity", "genes": ["TP53", "MDM2", "ATM", "CHK2", "CDKN1A", "BAX"]},
    "R-HSA-2173789": {"name": "TP53 regulates transcription of cell cycle genes", "genes": ["TP53", "CDKN1A", "GADD45A", "14-3-3σ", "TP53I3"]},
    "R-HSA-2173790": {"name": "TP53 regulates transcription of apoptotic genes", "genes": ["TP53", "BAX", "PUMA", "NOXA", "FAS", "DR5"]},
    "R-HSA-2173791": {"name": "TP53 regulates transcription of DNA repair genes", "genes": ["TP53", "XPC", "DDB2", "PCNA", "RRM2B"]},
    "R-HSA-2173792": {"name": "TP53 regulates metabolic genes", "genes": ["TP53", "SCO2", "GLUT1", "HK2", "PFKFB3"]},
    "R-HSA-2173793": {"name": "TP53 regulates angiogenic factors", "genes": ["TP53", "VEGFA", "TSP1", "BAI1", "CD82"]},
    "R-HSA-2173794": {"name": "TP53 regulates senescence", "genes": ["TP53", "CDKN1A", "IL6", "IL8", "CXCL1"]},
    "R-HSA-2173795": {"name": "Regulation of TP53 expression", "genes": ["TP53", "MDM2", "MIR34A", "MIR143", "MIR145"]},
    "R-HSA-2219530": {"name": "Cell-extracellular matrix interactions", "genes": ["ITGA5", "ITGB1", "COL1A1", "FN1", "CD44", "MMP2"]},
    "R-HSA-2219531": {"name": "Cell-cell communication", "genes": ["CDH1", "CDH2", "GJA1", "DLL1", "JAG1", "NOTCH1"]},
    "R-HSA-2221654": {"name": "Membrane Trafficking", "genes": ["AP2M1", "CLTC", "DNM1", "SNAP25", "STX1A", "VAMP2"]},
    "R-HSA-2242066": {"name": "Immunoregulatory interactions between a Lymphoid and a non-Lymphoid cell", "genes": ["CD80", "CD86", "CD28", "CTLA4", "PDCD1", "CD274"]},
    "R-HSA-2243750": {"name": "Neutrophil degranulation", "genes": ["MPO", "ELANE", "PRTN3", "MMP8", "MMP9", "NGAL"]},
    "R-HSA-2243751": {"name": "Defensins", "genes": ["DEFA1", "DEFA3", "DEFB1", "DEFB4A", "CAMP", "LF"]},
    "R-HSA-2243752": {"name": "Class I MHC mediated antigen processing & presentation", "genes": ["HLA-A", "HLA-B", "HLA-C", "B2M", "TAP1", "PSMB8"]},
    "R-HSA-2243753": {"name": "Class II MHC mediated antigen processing & presentation", "genes": ["HLA-DRA", "HLA-DRB1", "HLA-DQA1", "HLA-DQB1", "CD74", "CTSB"]},
    "R-HSA-2243754": {"name": "Cross-presentation of particulate exogenous antigens (phagosomes)", "genes": ["HLA-A", "HLA-B", "TAP1", "SEC61A1", "CALR"]},
    "R-HSA-2243755": {"name": "Antigen processing-Cross presentation", "genes": ["HLA-A", "HLA-B", "B2M", "TAP1", "TAP2"]},
    "R-HSA-2243756": {"name": "PD-1 signaling", "genes": ["PDCD1", "CD274", "PDCD1LG2", "PTPN11", "PIK3CA", "AKT1"]},
    "R-HSA-2243757": {"name": "CTLA4 inhibitory signaling", "genes": ["CTLA4", "CD80", "CD86", "PP2A", "SHP2"]},
    "R-HSA-2243758": {"name": "Costimulation by CD28 family", "genes": ["CD28", "CD80", "CD86", "PIK3CA", "AKT1", "IL2"]},
    "R-HSA-2243759": {"name": "Inhibitory PD-1 signaling", "genes": ["PDCD1", "CD274", "PDCD1LG2", "SHP1", "SHP2"]},
    "R-HSA-2243930": {"name": "Integrin cell surface interactions", "genes": ["ITGA1", "ITGB1", "COL1A1", "FN1", "VCAM1", "ICAM1"]},
    "R-HSA-2243931": {"name": "Non-integrin membrane-ECM interactions", "genes": ["CD44", "SDC1", "SDC2", "DAG1", "ITGA6"]},
    "R-HSA-2243932": {"name": "ECM proteoglycans", "genes": ["ACAN", "VCAN", "BGN", "DCN", "HSPG2", "SDC1"]},
    "R-HSA-2243933": {"name": "Collagen formation", "genes": ["COL1A1", "COL1A2", "COL3A1", "P4HA1", "P4HA2", "LOX"]},
    "R-HSA-2243934": {"name": "Elastic fibre formation", "genes": ["ELN", "FBN1", "FBN2", "LTBP1", "LTBP2", "MFAP5"]},
    "R-HSA-2243935": {"name": "Assembly of collagen fibrils and other multimeric structures", "genes": ["COL1A1", "COL5A1", "COL11A1", "BGN", "DCN", "FMOD"]},
    "R-HSA-2243936": {"name": "Collagen degradation", "genes": ["MMP1", "MMP2", "MMP8", "MMP9", "MMP13", "CTSB"]},
    "R-HSA-2243937": {"name": "Degradation of the extracellular matrix", "genes": ["MMP1", "MMP2", "MMP3", "MMP9", "ADAMTS1", "ADAMTS4"]},
    "R-HSA-2243938": {"name": "Extracellular matrix organization", "genes": ["COL1A1", "FN1", "ACAN", "ELN", "FBN1", "MMP2"]},
    "R-HSA-2243939": {"name": "Activation of Matrix Metalloproteinases", "genes": ["MMP1", "MMP2", "MMP3", "MMP9", "PLG", "FURIN"]},
    "R-HSA-2243940": {"name": "Glycosaminoglycan metabolism", "genes": ["XYLT1", "XYLT2", "CHSY1", "CHPF", "HYAL1", "HYAL2"]},
    "R-HSA-2262750": {"name": "Senescence-Associated Secretory Phenotype (SASP)", "genes": ["IL6", "IL8", "CXCL1", "CXCL2", "TNF", "TGFB1"]},
    "R-HSA-2262751": {"name": "Senescence-associated heterochromatin foci formation", "genes": ["HP1", "SUV39H1", "KAP1", "TP53", "RB1"]},
    "R-HSA-2262752": {"name": "Oxidative Stress Induced Senescence", "genes": ["TP53", "CDKN1A", "CDKN2A", "SOD1", "CAT", "GPX1"]},
    "R-HSA-2262753": {"name": "Oncogene Induced Senescence", "genes": ["HRAS", "BRAF", "TP53", "CDKN2A", "RB1", "ARF"]},
    "R-HSA-2262754": {"name": "Telomere Stress Induced Senescence", "genes": ["TERT", "TERC", "TRF1", "TRF2", "POT1", "TP53"]},
    "R-HSA-2262755": {"name": "DNA Damage Induced Senescence", "genes": ["ATM", "ATR", "TP53", "CDKN1A", "CHK1", "CHK2"]},
    "R-HSA-2262756": {"name": "SASP factors mediate signaling in the tumor microenvironment", "genes": ["IL6", "IL8", "CXCL1", "VEGFA", "TGFB1", "MMP9"]},
    "R-HSA-2262757": {"name": "Cellular Senescence", "genes": ["TP53", "CDKN1A", "CDKN2A", "RB1", "IL6", "MMP9"]},
    "R-HSA-2262758": {"name": "Senescence-Associated Secretory Phenotype", "genes": ["IL6", "IL8", "CXCL1", "CXCL2", "TNF", "MMP3"]},
}


def load_pathway_database(database: str = "KEGG") -> Dict[str, Dict]:
    if database == "KEGG":
        return KEGG_PATHWAYS
    elif database == "Reactome":
        return REACTOME_PATHWAYS
    elif database == "both":
        combined = {}
        combined.update(KEGG_PATHWAYS)
        combined.update(REACTOME_PATHWAYS)
        return combined
    else:
        raise ValueError(f"Unknown database: {database}")


def fisher_exact_test(
    n_genes_in_pathway: int,
    n_genes_total: int,
    n_genes_in_list: int,
    n_pathway_genes_in_list: int
) -> float:
    table = [
        [n_pathway_genes_in_list, n_genes_in_pathway - n_pathway_genes_in_list],
        [n_genes_in_list - n_pathway_genes_in_list, n_genes_total - n_genes_in_pathway - n_genes_in_list + n_pathway_genes_in_list]
    ]
    
    try:
        oddsratio, p_value = stats.fisher_exact(table, alternative="greater")
        return p_value
    except Exception as e:
        logger.warning(f"Fisher's exact test failed: {e}")
        return 1.0


def calculate_enrichment_factor(
    n_pathway_genes_in_list: int,
    n_genes_in_list: int,
    n_genes_in_pathway: int,
    n_genes_total: int
) -> float:
    if n_genes_in_list == 0 or n_genes_in_pathway == 0:
        return 0.0
    
    ratio_in_list = n_pathway_genes_in_list / n_genes_in_list
    ratio_in_bg = n_genes_in_pathway / n_genes_total
    
    if ratio_in_bg == 0:
        return float('inf')
    
    return ratio_in_list / ratio_in_bg


def pathway_enrichment_analysis(
    gene_ids: List[str],
    database: str = "both",
    background_genes: Optional[List[str]] = None,
    p_value_cutoff: float = 0.05,
    min_gene_count: int = 2
) -> Dict:
    pathways_db = load_pathway_database(database)
    
    if background_genes is None:
        all_genes = set()
        for pathway_info in pathways_db.values():
            all_genes.update(pathway_info["genes"])
        background_genes = list(all_genes)
    
    background_set = set(background_genes)
    gene_set = set(gene_ids) & background_set
    
    if len(gene_set) == 0:
        logger.warning("No genes found in background set")
        return {
            "pathways": [],
            "total_pathways": 0,
            "significant_count": 0
        }
    
    n_genes_total = len(background_genes)
    n_genes_in_list = len(gene_set)
    
    results = []
    
    for pathway_id, pathway_info in pathways_db.items():
        pathway_genes = set(pathway_info["genes"]) & background_set
        n_genes_in_pathway = len(pathway_genes)
        
        if n_genes_in_pathway < min_gene_count:
            continue
        
        overlapping_genes = gene_set & pathway_genes
        n_pathway_genes_in_list = len(overlapping_genes)
        
        if n_pathway_genes_in_list < min_gene_count:
            continue
        
        p_value = fisher_exact_test(
            n_genes_in_pathway,
            n_genes_total,
            n_genes_in_list,
            n_pathway_genes_in_list
        )
        
        gene_ratio = n_pathway_genes_in_list / n_genes_in_list if n_genes_in_list > 0 else 0
        bg_ratio = n_genes_in_pathway / n_genes_total if n_genes_total > 0 else 0
        enrichment_factor = calculate_enrichment_factor(
            n_pathway_genes_in_list,
            n_genes_in_list,
            n_genes_in_pathway,
            n_genes_total
        )
        
        results.append({
            "id": pathway_id,
            "name": pathway_info["name"],
            "database": "KEGG" if pathway_id.startswith("hsa") else "Reactome",
            "gene_count": n_pathway_genes_in_list,
            "gene_ratio": gene_ratio,
            "bg_ratio": bg_ratio,
            "p_value": p_value,
            "adjusted_p_value": p_value,
            "enrichment_factor": enrichment_factor,
            "genes": sorted(list(overlapping_genes))
        })
    
    if len(results) > 0:
        p_values = [r["p_value"] for r in results]
        reject, pvals_corrected, _, _ = multipletests(
            p_values,
            method="fdr_bh",
            alpha=p_value_cutoff
        )
        
        for i, r in enumerate(results):
            r["adjusted_p_value"] = pvals_corrected[i]
    
    results.sort(key=lambda x: x["adjusted_p_value"])
    
    significant_results = [
        r for r in results
        if r["adjusted_p_value"] < p_value_cutoff
    ]
    
    return {
        "pathways": results,
        "total_pathways": len(results),
        "significant_count": len(significant_results)
    }


def generate_gene_set(
    n_genes: int = 50,
    seed: Optional[int] = None
) -> List[str]:
    all_genes = set()
    for pathway_info in KEGG_PATHWAYS.values():
        all_genes.update(pathway_info["genes"])
    for pathway_info in REACTOME_PATHWAYS.values():
        all_genes.update(pathway_info["genes"])
    
    gene_list = sorted(list(all_genes))
    
    if seed is not None:
        np.random.seed(seed)
    
    n_selected = min(n_genes, len(gene_list))
    indices = np.random.choice(len(gene_list), n_selected, replace=False)
    
    return [gene_list[i] for i in indices]


def calculate_gene_overlap(
    genes1: List[str],
    genes2: List[str]
) -> Dict:
    set1 = set(genes1)
    set2 = set(genes2)
    
    intersection = set1 & set2
    union = set1 | set2
    
    return {
        "intersection": sorted(list(intersection)),
        "union": sorted(list(union)),
        "intersection_size": len(intersection),
        "union_size": len(union),
        "jaccard_similarity": len(intersection) / len(union) if len(union) > 0 else 0,
        "overlap_coefficient": len(intersection) / min(len(set1), len(set2)) if min(len(set1), len(set2)) > 0 else 0
    }
