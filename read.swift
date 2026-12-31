import Foundation
import Vision
let request = VNRecognizeTextRequest()
request.usesCPUOnly = true
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
let data = FileHandle.standardInput.readDataToEndOfFile()
do { try VNImageRequestHandler(data:data,options:[:]).perform([request]) } catch { exit(1) }
for observation in request.results ?? [] {
    if let text = observation.topCandidates(1).first, text.confidence >= 0.6 {
        print(text.string)
    }
}
