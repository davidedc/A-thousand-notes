# coding=utf-8

from helper_routines import checkPath
from helper_routines import getNotesFileNames
from helper_routines import getFileNames
from helper_routines import getAttachmentsDirectoryNames
from helper_routines import bearEscapeDirectoryName
from helper_routines import quotePathForShell
from helper_routines import printProgress

import sys
import codecs
#import urllib

from subprocess import call
import re
from urllib.parse import unquote
import string

import argparse
import os


parser = argparse.ArgumentParser(description="My parser")
parser.add_argument('path')
parser.add_argument('-f', '--fix-assets-references', action='store_true')
args = parser.parse_args()

notesPath = os.path.join(args.path, '') # add trailing slash if it's not there
assetsPath = notesPath + "assets/"


checkPath(notesPath)
checkPath(assetsPath)

NOTES_ABSOLUTE_PATH = "file://" + os.path.abspath(notesPath) + "/"
ASSETS_ABSOLUTE_PATH = NOTES_ABSOLUTE_PATH + "assets/"

notesFileNames = getNotesFileNames(notesPath)
# only the note with the same name as an assets folder may link into it: look it up directly
# instead of going through every note for every folder and every file (hours on 35k notes)
notesByLowerName = {}
for name in notesFileNames:
    notesByLowerName.setdefault(name[:-3].lower(), []).append(name)
attachmentsDirectoryNames = getAttachmentsDirectoryNames(assetsPath)

print(notesPath)
print(args.fix_assets_references)
#quit()

"""
for eachDirectory in attachmentsDirectoryNames:
    originalDirectoryPath = notesPath + eachDirectory

    assetsFiles = getFileNames(originalDirectoryPath)

    print("    checking we can access assets directory: " + eachDirectory)

    if len(assetsFiles) == 0:
        print("      WARNING: NO ASSETS (directory can be deleted?) " + originalDirectoryPath)
"""

iteration = 0

for eachDirectory in attachmentsDirectoryNames:

    iteration = iteration + 1

    #if eachDirectory.lower().find("illustrated group theory".lower()) == -1:
    #    #print("skipping " + eachDirectory)
    #    continue

    # -------- directory name and progress bar
    sys.stdout.write('\033[2K\033[1G') # erase and go to beginning of line with directory name
    print(eachDirectory)
    printProgress(iteration, len(attachmentsDirectoryNames))
    sys.stdout.write("\033[F") # go up to the line with the directory name
    # anything printed from here on will just be added to the section
    # before the directory name and the progress bar

    originalDirectoryPath = assetsPath + eachDirectory

    eachDirectoryStem = eachDirectory.rstrip().rstrip(string.digits).rstrip()


    # plainReferencesToDirectory = unicode("![](" + urllib.quote(eachDirectory.encode('utf8')))
    eachDirectory_bearEscaped = bearEscapeDirectoryName(eachDirectory)
    eachDirectory_bearEscaped_lower = eachDirectory_bearEscaped.lower()

    plainReferencesToDirectory = str("![](assets/" + eachDirectory_bearEscaped + "/")
    plainReferencesToDirectory_lower = plainReferencesToDirectory.lower()

    referencesToDirectoryCount = 0
    notesPointingToDir = []

    for noteFileName in notesByLowerName.get(eachDirectory.lower(), []):

        #if noteFileName.lower().find(eachDirectoryStem.lower()) == -1:
        #    continue

        noteFilePath = notesPath + "/" + noteFileName

        with codecs.open(noteFilePath, 'r', encoding='utf-8') as file:
            data = file.read()
            data_lower = data.lower()
            file.close()


            if data_lower.find(plainReferencesToDirectory_lower) != -1:
                notesPointingToDir.append(noteFileName)
                referencesToDirectoryCount = referencesToDirectoryCount + 1

            complexMarkdownOccurrences_re = re.compile('\\[[^\\]]*\\]\\(' + re.escape(ASSETS_ABSOLUTE_PATH.lower() + eachDirectory_bearEscaped_lower + "/"))
            #print(complexMarkdownOccurrences_re.pattern)
            #print(data_lower)
            if re.search(complexMarkdownOccurrences_re, data_lower):
                #print(" " + eachDirectory + " found (also) in form [something](directory) in note " + noteFileName)
                if noteFileName not in notesPointingToDir:
                    notesPointingToDir.append(noteFileName)
                    referencesToDirectoryCount = referencesToDirectoryCount + 1

            complexMarkdownOccurrences_re = re.compile('\\[[^\\]]*\\]\\(' + re.escape("assets/" + eachDirectory_bearEscaped_lower + "/"))
            #print(complexMarkdownOccurrences_re.pattern)
            #print(data_lower)
            if re.search(complexMarkdownOccurrences_re, data_lower):
                #print(" " + eachDirectory + " found (also) in form [something](directory) in note " + noteFileName)
                if noteFileName not in notesPointingToDir:
                    notesPointingToDir.append(noteFileName)
                    referencesToDirectoryCount = referencesToDirectoryCount + 1

            # any other link form (alt text, title, HTML, percent-encoding): the folder's path appears in the note
            if noteFileName not in notesPointingToDir and ("assets/" + eachDirectory + "/").lower() in unquote(data_lower):
                notesPointingToDir.append(noteFileName)
                referencesToDirectoryCount = referencesToDirectoryCount + 1


    if referencesToDirectoryCount == 0:
        print("ERROR: " + str(referencesToDirectoryCount) + " notes referencing directory " + eachDirectory)

    elif referencesToDirectoryCount > 1:
        print("ERROR: " + str(referencesToDirectoryCount) + " notes referencing directory " + eachDirectory + " :")
        for noteFileName in notesPointingToDir:
            print("  " + noteFileName)

    elif referencesToDirectoryCount == 1:
        assetsFiles = getFileNames(originalDirectoryPath)

        #print("    checking all assets:")

        if len(assetsFiles) == 0:
            print("      WARNING: NO ASSETS (directory can be deleted?) " + originalDirectoryPath)

        for assetFile in assetsFiles:
            #print("      " + assetFile)

            if assetFile == ".DS_Store":
                continue

            # all file types that need a link with absolute path TO THE DIRECTORY
            #if not (assetFile.endswith(".psd") or assetFile.endswith(".zip") or assetFile.endswith(".pde") or assetFile.endswith(".swf")  or assetFile.endswith(".xlsb") or assetFile.endswith(".xlsx") or assetFile.endswith(".js") or assetFile.endswith(".love")):
            #    continue


            assetFile_lower = assetFile.lower()
            assetFile_bearEscaped = bearEscapeDirectoryName(assetFile)
            #assetFile_bearEscaped = assetFile_bearEscaped.replace(u"?","%3F")
            assetFile_bearEscaped_lower = assetFile_bearEscaped.lower()


            howManyFilesPointToAsset = 0
            notesPointingToAsset = []

            for noteFileName in notesByLowerName.get(eachDirectory.lower(), []):

                #if noteFileNameStem.lower() != eachDirectoryStem.lower():
                #    continue

                #print("MATCH!!!! checking with note: " + noteFileName)

                noteFilePath = notesPath + "/" + noteFileName

                with codecs.open(noteFilePath, 'r', encoding='utf-8') as file:
                    data = file.read()
                    data_lower = data.lower()
                    file.close()


                    # ---------------------------------------------------------
                    plainReferencesToAsset = re.compile(re.escape("![](assets/" + eachDirectory_bearEscaped_lower + "/" + assetFile_bearEscaped_lower + ")"))
                    #print(plainReferencesToAsset.pattern)
                    #print(data_lower)
                    if re.search(plainReferencesToAsset, data_lower):
                        #print(" " + assetFile + " found (also) in form [something](directory) in note " + noteFileName)
                        if noteFileName not in notesPointingToAsset:
                            notesPointingToAsset.append(noteFileName)
                            howManyFilesPointToAsset = howManyFilesPointToAsset + 1


                    # ---------------------------------------------------------
                    complexMarkdownOccurrences_re = re.compile('\\[[^\\]]*\\]\\(' + re.escape(ASSETS_ABSOLUTE_PATH.lower() + eachDirectory_bearEscaped_lower + "/" + assetFile_bearEscaped_lower + ")"))
                    #print(complexMarkdownOccurrences_re.pattern)
                    #print(data_lower)
                    if re.search(complexMarkdownOccurrences_re, data_lower):
                        #print(" " + assetFile + " found (also) in form [something](directory) in note " + noteFileName)
                        if noteFileName not in notesPointingToAsset:
                            notesPointingToAsset.append(noteFileName)
                            howManyFilesPointToAsset = howManyFilesPointToAsset + 1


                    # ---------------------------------------------------------
                    markdownLinkToDirectory_re = re.compile(re.escape("[" + assetFile_lower + "](" + ASSETS_ABSOLUTE_PATH.lower() + eachDirectory_bearEscaped_lower + "/)" ))
                    #print(markdownLinkToDirectory_re.pattern)
                    #print(data_lower)
                    if re.search(markdownLinkToDirectory_re, data_lower):
                        if noteFileName not in notesPointingToAsset:
                            notesPointingToAsset.append(noteFileName)
                            howManyFilesPointToAsset = howManyFilesPointToAsset + 1


                    # ---------------------------------------------------------
                    # TODO THESE REFERENCES HERE WILL HAVE TO BE FIXED
                    htmlLinkToFileOccurrences_re = re.compile(re.escape("<a href='" + assetFile_bearEscaped_lower + "'>" + assetFile_lower + "</a>" ))
                    #print(htmlLinkToFileOccurrences_re.pattern)
                    #print(data_lower)
                    if re.search(htmlLinkToFileOccurrences_re, data_lower):
                        print("html ref " + eachDirectory + "/" + assetFile + " in " + noteFileName)
                        if noteFileName not in notesPointingToAsset:
                            notesPointingToAsset.append(noteFileName)
                            howManyFilesPointToAsset = howManyFilesPointToAsset + 1

                    # any other link form (alt text, title, plain link, percent-encoding): the file's path appears in the note
                    if noteFileName not in notesPointingToAsset and ("assets/" + eachDirectory + "/" + assetFile).lower() in unquote(data_lower):
                        notesPointingToAsset.append(noteFileName)
                        howManyFilesPointToAsset = howManyFilesPointToAsset + 1


            if howManyFilesPointToAsset == 0:
                print("      ERROR: counter: " + str(howManyFilesPointToAsset) + " for asset " + eachDirectory + "/" + assetFile)

                if args.fix_assets_references:

                    try:
                        #print(noteFilePath)
                        with codecs.open(noteFilePath, 'r', encoding='utf-8') as file:
                            data = file.read()
                            file.close()


                            """
                            assetFile_butWebp = assetFile[:-4] + ".webp"
                            assetFile_butWebp_lower = assetFile_butWebp.lower()
                            assetFile_butWebp_bearEscaped = bearEscapeDirectoryName(assetFile_butWebp)
                            #assetFile_butWebp_bearEscaped = assetFile_butWebp_bearEscaped.replace(u"?","%3F")
                            assetFile_butWebp_bearEscaped_lower = assetFile_butWebp_bearEscaped.lower()


                            # example:
                            # <a href='main-qimg-d704ccd59944418e7f3c5e5810caf505.webp'>main-qimg-d704ccd59944418e7f3c5e5810caf505.webp</a>
                            htmlLinkToFileOccurrences_re = re.compile(re.escape("<a href='" + assetFile_butWebp_bearEscaped_lower + "'>" + assetFile_butWebp_lower + "</a>" ), re.IGNORECASE)
                            assetLinkAsItShouldBe = "![]("+ eachDirectory_bearEscaped + "/" + assetFile_bearEscaped +")"
                            #insensitive_re = re.compile(re.escape(plainReferencesToAsset), re.IGNORECASE)
                            data_new = re.sub(htmlLinkToFileOccurrences_re, assetLinkAsItShouldBe, data)

                            if data_new != data:
                                with codecs.open(noteFilePath, 'w', encoding='utf-8') as fileW:
                                    print("          changing links in " + noteFilePath)
                                    fileW.write(data_new)
                                    fileW.close()
                                    #raw_input("Press Enter to continue...")
                            """



                            """
                            assetFile_butWebp = assetFile[:-4] + ".octet-stream"
                            assetFile_butWebp_lower = assetFile_butWebp.lower()
                            assetFile_butWebp_bearEscaped = bearEscapeDirectoryName(assetFile_butWebp)
                            #assetFile_butWebp_bearEscaped = assetFile_butWebp_bearEscaped.replace(u"?","%3F")
                            assetFile_butWebp_bearEscaped_lower = assetFile_butWebp_bearEscaped.lower()


                            htmlLinkToFileOccurrences_re = re.compile(re.escape("<a href='" + assetFile_butWebp_bearEscaped_lower + "'>" + assetFile_butWebp_lower + "</a>" ), re.IGNORECASE)
                            assetLinkAsItShouldBe = "![]("+ eachDirectory_bearEscaped + "/" + assetFile_bearEscaped +")"
                            #insensitive_re = re.compile(re.escape(plainReferencesToAsset), re.IGNORECASE)
                            data_new = re.sub(htmlLinkToFileOccurrences_re, assetLinkAsItShouldBe, data)

                            if data_new != data:
                                with codecs.open(noteFilePath, 'w', encoding='utf-8') as fileW:
                                    print("          changing links in " + noteFilePath)
                                    fileW.write(data_new)
                                    fileW.close()
                                    #raw_input("Press Enter to continue...")
                            """

                            """
                            # example:
                            #<a href='image_23%2033.octet-stream'>image_23 33.octet-stream</a>
                            #[image_23 33.html](file:///Users/davidedellacasa/Public/10000notes/duct%20tape%20typography%20-%20Google%20Search/image_23%2033.html)

                            assetFile_butWebp = assetFile[:-5] + ".octet-stream"
                            assetFile_butWebp_lower = assetFile_butWebp.lower()
                            assetFile_butWebp_bearEscaped = bearEscapeDirectoryName(assetFile_butWebp)
                            #assetFile_butWebp_bearEscaped = assetFile_butWebp_bearEscaped.replace(u"?","%3F")
                            assetFile_butWebp_bearEscaped_lower = assetFile_butWebp_bearEscaped.lower()


                            htmlLinkToFileOccurrences_re = re.compile(re.escape("<a href='" + assetFile_butWebp_bearEscaped_lower + "'>" + assetFile_butWebp_lower + "</a>" ), re.IGNORECASE)
                            assetLinkAsItShouldBe = "["+ assetFile +"]("+ NOTES_ABSOLUTE_PATH + eachDirectory_bearEscaped + "/" + assetFile_bearEscaped +")"
                            #insensitive_re = re.compile(re.escape(plainReferencesToAsset), re.IGNORECASE)
                            data_new = re.sub(htmlLinkToFileOccurrences_re, assetLinkAsItShouldBe, data)

                            if data_new != data:
                                with codecs.open(noteFilePath, 'w', encoding='utf-8') as fileW:
                                    print("          changing links in " + noteFilePath)
                                    fileW.write(data_new)
                                    fileW.close()
                                    #raw_input("Press Enter to continue...")
                            """

                            """
                            # for octet-stream -> jpeg
                            assetFile_butWebp = assetFile[:-5] + ".octet-stream"
                            assetFile_butWebp_lower = assetFile_butWebp.lower()
                            assetFile_butWebp_bearEscaped = bearEscapeDirectoryName(assetFile_butWebp)
                            #assetFile_butWebp_bearEscaped = assetFile_butWebp_bearEscaped.replace(u"?","%3F")
                            assetFile_butWebp_bearEscaped_lower = assetFile_butWebp_bearEscaped.lower()


                            htmlLinkToFileOccurrences_re = re.compile(re.escape("<a href='" + assetFile_butWebp_bearEscaped_lower + "'>" + assetFile_butWebp_lower + "</a>" ), re.IGNORECASE)
                            assetLinkAsItShouldBe = "![]("+ eachDirectory_bearEscaped + "/" + assetFile_bearEscaped +")"
                            #insensitive_re = re.compile(re.escape(plainReferencesToAsset), re.IGNORECASE)
                            data_new = re.sub(htmlLinkToFileOccurrences_re, assetLinkAsItShouldBe, data)

                            if data_new != data:
                                with codecs.open(noteFilePath, 'w', encoding='utf-8') as fileW:
                                    print("          changing links in " + noteFilePath)
                                    fileW.write(data_new)
                                    fileW.close()
                                    #raw_input("Press Enter to continue...")
                            """

                            """
                            # for svg+xml -> svg
                            assetFile_butWebp = assetFile + "+xml"
                            assetFile_butWebp_lower = assetFile_butWebp.lower()
                            assetFile_butWebp_bearEscaped = bearEscapeDirectoryName(assetFile_butWebp)
                            #assetFile_butWebp_bearEscaped = assetFile_butWebp_bearEscaped.replace(u"?","%3F")
                            assetFile_butWebp_bearEscaped_lower = assetFile_butWebp_bearEscaped.lower()


                            htmlLinkToFileOccurrences_re = re.compile(re.escape("<a href='" + assetFile_butWebp_bearEscaped_lower + "'>" + assetFile_butWebp_lower + "</a>" ), re.IGNORECASE)
                            print(htmlLinkToFileOccurrences_re.pattern)
                            assetLinkAsItShouldBe = "![]("+ eachDirectory_bearEscaped + "/" + assetFile_bearEscaped +")"
                            #print("it should be: " + assetLinkAsItShouldBe)
                            #insensitive_re = re.compile(re.escape(plainReferencesToAsset), re.IGNORECASE)
                            data_new = re.sub(htmlLinkToFileOccurrences_re, assetLinkAsItShouldBe, data)

                            if data_new != data:
                                with codecs.open(noteFilePath, 'w', encoding='utf-8') as fileW:
                                    print("          changing links in " + noteFilePath)
                                    fileW.write(data_new)
                                    fileW.close()
                                    #raw_input("Press Enter to continue...")
                            #else:
                            #    print("          no substitution in " + noteFilePath)
                            """

 

                    except Exception as e:
                        print("ERROR: " + str(e) )
            elif howManyFilesPointToAsset == 1:
                if args.fix_assets_references:

                    try:
                        #print(noteFilePath)
                        with codecs.open(noteFilePath, 'r', encoding='utf-8') as file:
                            data = file.read()
                            file.close()

                            htmlLinkToFileOccurrences_re = re.compile(re.escape("<a href='" + assetFile_bearEscaped_lower + "'>" + assetFile_lower + "</a>" ), re.IGNORECASE)

                            # all file types that can be embedded with relative path
                            #assetLinkAsItShouldBe = "![]("+ eachDirectory_bearEscaped + "/" + assetFile_bearEscaped +")"
                            
                            # all file types that need a link with absolute path TO THE DIRECTORY
                            assetLinkAsItShouldBe = "["+assetFile+"]("+ NOTES_ABSOLUTE_PATH + eachDirectory_bearEscaped + "/)"

                            #insensitive_re = re.compile(re.escape(plainReferencesToAsset), re.IGNORECASE)
                            data_new = re.sub(htmlLinkToFileOccurrences_re, assetLinkAsItShouldBe, data)

                            if data_new != data:
                                with codecs.open(noteFilePath, 'w', encoding='utf-8') as fileW:
                                    print("          changing links in " + noteFilePath)
                                    fileW.write(data_new)
                                    fileW.close()
                                    #raw_input("Press Enter to continue...")


                    except Exception as e:
                        print("ERROR: " + str(e) )


            elif howManyFilesPointToAsset > 1:
                print("      ERROR: counter: " + str(howManyFilesPointToAsset) + " for asset " + eachDirectory + "/" + assetFile)
                for noteFilePointingToAssetName in notesPointingToAsset:
                    print("        " + noteFilePointingToAssetName)


