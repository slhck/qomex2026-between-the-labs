# Between the Labs: Analysis Data and Scripts

Data and analysis scripts for the paper:

> W. Robitza and A. Raake, "Between the Labs: An Analysis of Individual Rating Biases in Multi-Lab Subjective Experiments", in *Proc. 17th International Conference on Quality of Multimedia Experience (QoMEX 2026)*, 2026.

The analysis uses the VQEG Multimedia Phase 2 (VQEG-MM2) dataset, comprising 213 subjects across 10 laboratory conditions in four countries rating 60 audiovisual stimuli on a five-point ACR scale.

## Citation

If you use this data or code, please cite the paper. A `CITATION.cff` file is provided in this repository. BibTeX:

```bibtex
@inproceedings{robitza2026betweenlabs,
  author    = {Robitza, Werner and Raake, Alexander},
  title     = {Between the Labs: An Analysis of Individual Rating Biases in Multi-Lab Subjective Experiments},
  booktitle = {Proc. 17th International Conference on Quality of Multimedia Experience (QoMEX)},
  year      = {2026},
}
```

## Repository Structure

- `data/` - raw subjective rating data (Excel), see https://www.cdvl.org/members-section/view-file/?videoid=2525
- `scripts/` - python analysis scripts (use [uv](https://docs.astral.sh/uv/) for dependency management)
- `output/` - pre-computed SUREAL output (JSON) for pooled and per-lab analyses
- `plots/` - generated figures used in the paper

## Reproducing the Results

All scripts use [uv inline script metadata](https://docs.astral.sh/uv/guides/scripts/) and can be run directly. Install uv first:

    curl -LsSf https://astral.sh/uv/install.sh | sh

### Quick path (plots only)

The `output/` directory already contains SUREAL results, so you can regenerate the plots directly:

    cd scripts
    uv run analyze_between_lab_differences.py
    uv run analyze_pooling_confound.py

Plots are written to `plots/`.

### Full reproduction (including SUREAL)

To rerun the SUREAL analysis from scratch:

1. Convert the Excel data to SUREAL (legacy) Python dataset format:

       cd scripts
       uv run convert_mm2_to_sureal.py

2. Install SUREAL (check README) and run it on each dataset:

       pip install sureal

       sureal --dataset ../sureal_datasets/mm2_combined_dataset.py --models P910 --output-dir ../output/combined

       for i in $(seq 1 10); do
           sureal --dataset ../sureal_datasets/mm2_lab${i}_dataset.py --models P910 --output-dir ../output/lab${i}
       done

3. Then run the analysis scripts as above.

## License

The code in this repository is licensed under the MIT License.

Copyright (c) 2026 Werner Robitza and Alexander Raake

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the “Software”), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
