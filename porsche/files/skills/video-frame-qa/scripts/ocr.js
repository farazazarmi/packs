ObjC.import('Foundation'); ObjC.import('Vision'); ObjC.import('CoreImage');
// Vision text recognition. usage: osascript -l JavaScript ocr.js img1 [img2 ...]  -> JSON [{file, lines:[text...]}]
function run(argv){
  const out=[];
  for(const p of argv){
    const ci=$.CIImage.imageWithContentsOfURL($.NSURL.fileURLWithPath(p));
    const req=$.VNRecognizeTextRequest.alloc.init;
    req.recognitionLevel=0; req.usesLanguageCorrection=false;
    const h=$.VNImageRequestHandler.alloc.initWithCIImageOptions(ci,$({}));
    h.performRequestsError($([req]),Ref());
    const r=req.results; const lines=[];
    if(r && !r.isNil()) for(let i=0;i<r.count;i++){ const c=r.objectAtIndex(i).topCandidates(1);
      if(c && c.count) lines.push(ObjC.unwrap(c.objectAtIndex(0).string)); }
    out.push({file:p, lines:lines});
  }
  return JSON.stringify(out);
}
